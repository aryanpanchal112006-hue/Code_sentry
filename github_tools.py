"""READ-ONLY GitHub helpers. Nothing in this file writes to GitHub.

When MOCK_MODE=true, data comes from fixtures/<ACTIVE_FIXTURE>/ instead.
"""
import os

import requests
from github import Github

import config

LOG_TAIL_LINES = 150


def _fixture_path(name: str) -> str:
    return os.path.join(config.FIXTURES_DIR, config.ACTIVE_FIXTURE, name)


def _read_fixture(name: str) -> str:
    path = _fixture_path(name)
    if not os.path.exists(path):
        return f"ERROR: fixture file not found: {path}"
    with open(path, encoding="utf-8") as f:
        return f.read()


def _repo():
    if not config.GITHUB_TOKEN or not config.REPO:
        raise RuntimeError("GITHUB_TOKEN and REPO must be set in .env when MOCK_MODE=false")
    return Github(config.GITHUB_TOKEN).get_repo(config.REPO)


def get_logs(run_id) -> str:
    """Return the last 150 log lines of every failed job in a workflow run."""
    if config.MOCK_MODE:
        lines = _read_fixture("logs.txt").splitlines()
        return "\n".join(lines[-LOG_TAIL_LINES:])

    headers = {
        "Authorization": f"Bearer {config.GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    base = f"https://api.github.com/repos/{config.REPO}/actions"
    jobs_resp = requests.get(f"{base}/runs/{run_id}/jobs", headers=headers, timeout=30)
    jobs_resp.raise_for_status()
    failed = [j for j in jobs_resp.json().get("jobs", []) if j.get("conclusion") == "failure"]
    if not failed:
        return "No failed jobs found for this run."

    parts = []
    for job in failed:
        # GitHub redirects this endpoint to a temporary download URL; requests follows it.
        log_resp = requests.get(f"{base}/jobs/{job['id']}/logs", headers=headers, timeout=60)
        if log_resp.status_code != 200:
            parts.append(f"=== Job {job['name']} ===\nCould not fetch logs (HTTP {log_resp.status_code})")
            continue
        tail = "\n".join(log_resp.text.splitlines()[-LOG_TAIL_LINES:])
        parts.append(f"=== Job {job['name']} (id {job['id']}) ===\n{tail}")
    return "\n\n".join(parts)


def get_diff(pr_number) -> str:
    """Return the changed files and patches of a pull request."""
    if config.MOCK_MODE:
        return _read_fixture("diff.txt")
    if pr_number is None:
        return "No pull request is associated with this run."
    pr = _repo().get_pull(int(pr_number))
    return "\n\n".join(f"--- {f.filename}\n{f.patch or '(binary or no patch)'}" for f in pr.get_files())


def read_file(path: str, ref: str | None = None) -> str:
    """Return the decoded text of a file at a branch/commit ref."""
    if config.MOCK_MODE:
        return _read_fixture(os.path.basename(path))
    repo = _repo()
    contents = repo.get_contents(path, ref=ref) if ref else repo.get_contents(path)
    if isinstance(contents, list):
        return f"ERROR: {path} is a directory, not a file."
    return contents.decoded_content.decode("utf-8")
