"""Streamlit approval dashboard. Run with:  streamlit run dashboard.py"""
import streamlit as st

import agent
import config
import db
import write_actions

st.set_page_config(page_title="CI Failure Agent", layout="wide")
db.init_db()

st.title("CI Failure Agent — Approvals")
st.caption(f"Mode: {'MOCK (nothing is written to GitHub)' if config.MOCK_MODE else 'REAL GitHub'}")
if st.button("Refresh"):
    st.rerun()

pending = db.get_pending()
st.header(f"Pending fixes ({len(pending)})")
if not pending:
    st.info("No pending runs. Try:  python run_fixture.py fail_test")

for run in pending:
    rid = run["id"]
    with st.container(border=True):
        st.subheader(f"Run {run['run_id']} · {run['branch'] or '-'} · PR #{run['pr_number'] or '-'}")
        c1, c2 = st.columns(2)
        c1.metric("Failure type", run["failure_type"] or "-")
        c2.metric("Confidence", run["confidence"] or "-")
        st.markdown(f"**Root cause:** {run['root_cause']}")
        st.markdown(f"**File:** `{run['file_path']}`")
        diff = agent.make_diff(run["original_content"] or "", run["new_content"] or "", run["file_path"] or "file")
        st.code(diff or "(no changes)", language="diff")
        with st.expander("Agent trace"):
            for i, step in enumerate(run["trace"], 1):
                st.markdown(f"**{i}. {step.get('tool')}** `{step.get('input')}`")
                st.code(step.get("output_preview", ""))

        b1, b2, b3 = st.columns(3)
        try:
            if run["confidence"] == "low":
                b1.warning("Needs human review")
                if b2.button("Post as comment only", key=f"comment_{rid}"):
                    url = write_actions.comment_on_pr(run)
                    st.success(f"Comment posted: {url}")
                    st.rerun()
            else:
                if b1.button("Approve fix", key=f"approve_{rid}", type="primary"):
                    url = write_actions.open_fix_pr(run)
                    st.success(f"PR opened: {url}")
                    st.rerun()
            if b3.button("Reject", key=f"reject_{rid}"):
                write_actions.reject(run)
                st.rerun()
        except Exception as e:
            st.error(f"Action failed: {e}")

st.header("History")
history = [r for r in db.get_all() if r["status"] != "pending"]
if not history:
    st.write("No past runs yet.")
for r in history:
    link = f" — [{r['result_url']}]({r['result_url']})" if r.get("result_url") else ""
    st.markdown(f"- `{r['created_at']}` run **{r['run_id']}** · {r['failure_type'] or '-'} · **{r['status']}**{link}")
