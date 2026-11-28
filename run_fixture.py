"""Test the agent offline on a sample failure.

Usage:  python run_fixture.py fail_test    (or fail_lint, fail_dep)
Forces MOCK_MODE so nothing touches GitHub; only ANTHROPIC_API_KEY is needed.
"""
import os
import sys
import time

FIXTURES = {
    "fail_test": {"branch": "feature/discount", "pr_number": 101},
    "fail_lint": {"branch": "feature/greeting", "pr_number": 102},
    "fail_dep": {"branch": "feature/deps", "pr_number": 103},
}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in FIXTURES:
        print(f"Usage: python run_fixture.py [{' | '.join(FIXTURES)}]")
        sys.exit(1)
    name = sys.argv[1]

    # Must be set BEFORE importing config.
    os.environ["MOCK_MODE"] = "true"
    os.environ["ACTIVE_FIXTURE"] = name
    import agent  # noqa: E402

    run_id = f"{name}-{int(time.time())}"
    print(f"Running agent on fixture '{name}' (run_id={run_id})...")
    result = agent.investigate(run_id=run_id, repo="mock/repo", head_sha="mocksha", **FIXTURES[name])

    print("\n===== RESULT =====")
    print(f"status:       {result.get('status')}")
    print(f"failure_type: {result.get('failure_type')}")
    print(f"confidence:   {result.get('confidence')}")
    print(f"file_path:    {result.get('file_path')}")
    print(f"root_cause:   {result.get('root_cause')}")
    print("\n----- diff -----")
    print(result.get("diff") or "(none)")
    print("\nOpen the dashboard with:  streamlit run dashboard.py")


if __name__ == "__main__":
    main()
