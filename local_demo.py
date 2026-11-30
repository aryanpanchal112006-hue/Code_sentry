"""Real local demo of the whole loop, with no GitHub and no CI needed.

    python local_demo.py setup   # create demo_repo/ (a tiny project with a real bug)
    python local_demo.py run     # run its real tests; the agent investigates the real failure
    # ... open the dashboard, click Approve on the "local/demo_repo" run ...
    python local_demo.py apply   # apply the APPROVED fix to demo_repo/ and re-run the tests
    python local_demo.py reset   # put the bug back so you can demo again

What is real here: the failing tests, the file the agent reads, and the green
re-run after approval. What is not: GitHub (MOCK_MODE stays on, nothing is pushed).
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import time

os.environ["MOCK_MODE"] = "true"  # never touch GitHub from this script

ROOT = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(ROOT, "demo_repo")
ORIG = os.path.join(ROOT, "demo_repo_original")
APPLIED = os.path.join(ROOT, ".local_demo_applied")

FILES = {
    "cart.py": '''def line_total(price, quantity):
    """Total cost of one cart line."""
    return price + quantity


def cart_total(lines):
    """Total cost of a cart: a list of (price, quantity) pairs."""
    return sum(line_total(price, quantity) for price, quantity in lines)
''',
    "conftest.py": "# lets pytest import cart.py from this folder\n",
    "tests/test_cart.py": '''from cart import cart_total, line_total


def test_line_total():
    assert line_total(4, 3) == 12


def test_cart_total():
    assert cart_total([(4, 3), (10, 1)]) == 22
''',
}


def write_files(base):
    for rel, text in FILES.items():
        path = os.path.join(base, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def run_checks():
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider"],
        cwd=DEMO, capture_output=True, text=True, timeout=120,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},  # never reuse stale .pyc after a fix
    )
    return p.returncode, (p.stdout + p.stderr)


def safe_path(rel):
    """Only allow paths inside demo_repo/."""
    base = os.path.realpath(DEMO)
    full = os.path.realpath(os.path.join(base, rel))
    return full if full.startswith(base + os.sep) else None


def cmd_setup():
    write_files(ORIG)
    write_files(DEMO)
    print("Created demo_repo/ (with a real bug). Next: python local_demo.py run")


def cmd_reset():
    if not os.path.isdir(ORIG):
        return cmd_setup()
    shutil.rmtree(DEMO, ignore_errors=True)
    shutil.copytree(ORIG, DEMO)
    if os.path.exists(APPLIED):
        os.remove(APPLIED)
    print("Bug restored in demo_repo/. Next: python local_demo.py run")


def cmd_run():
    if not os.path.isdir(DEMO):
        print("demo_repo/ not found. Run: python local_demo.py setup")
        return
    code, out = run_checks()
    lines = out.splitlines()
    if code == 0:
        print("The tests already pass. Run `python local_demo.py reset` to put the bug back.")
        return
    print("=== Real test run in demo_repo/ FAILED ===")
    print("\n".join(lines[-12:]))
    print("\n=== Agent investigating ===")

    import agent
    import db
    import github_tools

    log_text = "\n".join(["$ pytest -q"] + lines[-150:])

    def get_logs(run_id):
        return log_text

    def get_diff(pr_number):
        return "No pull request is attached to this run."

    def read_file(path, ref=None):
        full = safe_path(path)
        if not full or not os.path.isfile(full):
            return f"ERROR: file '{path}' does not exist in this repository."
        with open(full, encoding="utf-8") as f:
            return f.read()

    github_tools.get_logs, github_tools.get_diff, github_tools.read_file = get_logs, get_diff, read_file
    if hasattr(db, "init_db"):
        db.init_db()

    row = agent.investigate(
        run_id=f"local-{int(time.time())}", repo="local/demo_repo",
        branch="local", head_sha="local", pr_number=None,
    )
    print("\n===== RESULT =====")
    print("status:      ", "escalated to a human" if row.get("escalated") else row.get("status"))
    print("failure_type:", row.get("failure_type"))
    print("confidence:  ", row.get("confidence"))
    print("file_path:   ", row.get("file_path"))
    print("root_cause:  ", row.get("root_cause"))
    if row.get("diff"):
        print("\n----- diff -----")
        print(row["diff"])
    print("\nNext: open the dashboard (streamlit run dashboard.py), click Approve on the")
    print("'local/demo_repo' run, then run: python local_demo.py apply")


def cmd_apply():
    import config

    try:
        conn = sqlite3.connect(config.DB_PATH)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT run_id, file_path, new_content FROM runs "
            "WHERE status='approved' AND repo LIKE 'local/%' ORDER BY id DESC"
        ).fetchall()
    except sqlite3.Error as e:
        print(f"Could not read the database ({e}). Run `python local_demo.py run` first.")
        return

    done = set()
    if os.path.exists(APPLIED):
        with open(APPLIED) as f:
            done = {line.strip() for line in f}
    todo = [r for r in rows if r["run_id"] not in done]
    if not todo:
        print("No approved local fix found. Click Approve on the 'local/demo_repo' run in the dashboard first.")
        return

    r = todo[0]
    target = safe_path(r["file_path"] or "")
    if not target or not r["new_content"]:
        print(f"Refusing to apply: unsafe path or empty fix ({r['file_path']!r}).")
        return

    with open(target, "w", encoding="utf-8") as f:
        f.write(r["new_content"])
    with open(APPLIED, "a") as f:
        f.write(r["run_id"] + "\n")
    print(f"Applied the approved fix to demo_repo/{r['file_path']}. Re-running the real tests...\n")

    code, out = run_checks()
    print("\n".join(out.splitlines()[-8:]))
    print("\nALL TESTS PASS" if code == 0 else "\nTests still failing: the fix did not work.")


def main():
    cmds = {"setup": cmd_setup, "run": cmd_run, "apply": cmd_apply, "reset": cmd_reset}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        print(__doc__)
        sys.exit(1)
    cmds[sys.argv[1]]()


if __name__ == "__main__":
    main()
