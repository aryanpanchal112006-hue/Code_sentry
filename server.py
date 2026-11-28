"""FastAPI webhook server. Run with:  uvicorn server:app --port 8000"""
import hashlib
import hmac
import json

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request

import agent
import config
import db

app = FastAPI(title="CI Failure Agent")
db.init_db()


def verify_signature(body: bytes, signature: str | None) -> bool:
    """Check GitHub's X-Hub-Signature-256 header using WEBHOOK_SECRET."""
    if not config.WEBHOOK_SECRET or not signature:
        return False
    expected = "sha256=" + hmac.new(config.WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def _run_agent_safely(**kwargs):
    try:
        agent.investigate(**kwargs)
    except Exception as e:
        print(f"[server] agent failed: {e}")
        db.save_run({**kwargs, "status": "error", "root_cause": f"Agent crashed: {e}"})


@app.get("/")
def health():
    return {"status": "ok", "mock_mode": config.MOCK_MODE}


@app.post("/webhook")
async def webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()
    if not verify_signature(body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=401, detail="Invalid signature")

    if request.headers.get("X-GitHub-Event") != "workflow_run":
        return {"ignored": "not a workflow_run event"}

    payload = json.loads(body)
    wr = payload.get("workflow_run") or {}
    if payload.get("action") != "completed" or wr.get("conclusion") != "failure":
        return {"ignored": "not a completed failure"}

    branch = wr.get("head_branch") or ""
    if branch.startswith("agent-fix/"):
        return {"ignored": "agent's own fix branch"}

    run_id = str(wr.get("id"))
    if db.run_exists(run_id):
        return {"ignored": "duplicate run_id"}

    prs = wr.get("pull_requests") or []
    pr_number = prs[0].get("number") if prs else None

    background_tasks.add_task(
        _run_agent_safely,
        run_id=run_id,
        repo=(payload.get("repository") or {}).get("full_name") or config.REPO,
        branch=branch,
        head_sha=wr.get("head_sha"),
        pr_number=pr_number,
    )
    return {"accepted": run_id}
