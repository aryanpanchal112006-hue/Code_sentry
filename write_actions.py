"""THE ONLY FILE ALLOWED TO WRITE TO GITHUB.

These functions are called only from the dashboard after a human clicks a button.
In MOCK_MODE they just print what they would do.
"""
from github import Github

import config
import db


def _repo():
    if not config.GITHUB_TOKEN:
        raise RuntimeError("GITHUB_TOKEN is not set in .env")
    return Github(config.GITHUB_TOKEN).get_repo(config.REPO)


def open_fix_pr(run: dict) -> str:
    """Create agent-fix/run-<id>, commit the fix, open a PR, mark approved. Returns PR URL."""
    branch_name = f"agent-fix/run-{run['run_id']}"
    title = f"[CI Agent] Fix {run['failure_type']} in {run['file_path']}"
    body = f"**Root cause:** {run['root_cause']}\n\nConfidence: {run['confidence']}\n\n_Approved by a human in the CI Failure Agent dashboard._"

    if config.MOCK_MODE:
        url = f"mock://pr/{branch_name}"
        print(f"[MOCK] Would create branch {branch_name} from {run['branch']}")
        print(f"[MOCK] Would commit new content to {run['file_path']}")
        print(f"[MOCK] Would open PR '{title}' into {run['branch']}")
        db.update_status(run["id"], "approved", url)
        return url

    repo = _repo()
    base_sha = repo.get_branch(run["branch"]).commit.sha
    repo.create_git_ref(ref=f"refs/heads/{branch_name}", sha=base_sha)
    existing = repo.get_contents(run["file_path"], ref=branch_name)
    repo.update_file(run["file_path"], f"CI Agent fix: {run['root_cause'][:60]}",
                     run["new_content"], existing.sha, branch=branch_name)
    pr = repo.create_pull(title=title, body=body, head=branch_name, base=run["branch"])
    db.update_status(run["id"], "approved", pr.html_url)
    return pr.html_url


def comment_on_pr(run: dict) -> str:
    """Post the diagnosis as a comment on the original PR (no code change)."""
    body = (f"### CI Failure Agent diagnosis\n**Type:** {run['failure_type']}\n"
            f"**Confidence:** {run['confidence']}\n**File:** `{run['file_path']}`\n\n"
            f"**Root cause:** {run['root_cause']}")

    if run.get("pr_number") is None:
        raise RuntimeError("This run has no pull request to comment on.")

    if config.MOCK_MODE:
        url = f"mock://pr/{run['pr_number']}#comment"
        print(f"[MOCK] Would comment on PR #{run['pr_number']}:\n{body}")
        db.update_status(run["id"], "approved", url)
        return url

    comment = _repo().get_issue(int(run["pr_number"])).create_comment(body)
    db.update_status(run["id"], "approved", comment.html_url)
    return comment.html_url


def reject(run: dict):
    """Reject only changes the DB; nothing is written to GitHub."""
    db.update_status(run["id"], "rejected")
