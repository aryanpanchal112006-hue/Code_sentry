# CI Failure Agent

When a GitHub Actions build fails, this agent reads the logs, the PR diff and the
relevant file, finds the root cause, proposes a full-file fix, and **waits for a
human to click Approve** in a dashboard before anything is written to GitHub.

Built with: Python 3.11+, Anthropic SDK (tool use, no frameworks), PyGithub,
requests, FastAPI + uvicorn, SQLite, Streamlit, python-dotenv.

## 1. Setup
```bash
cd ~/Desktop/"first agent"
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
```
Edit `.env`. For offline testing you only need `ANTHROPIC_API_KEY` and `MOCK_MODE=true`.
The model defaults to `claude-sonnet-5-5`; override with `ANTHROPIC_MODEL=...` in `.env` if needed.

## 2. Test offline with fixtures (no GitHub needed)
```bash
python run_fixture.py fail_test   # failing pytest
python run_fixture.py fail_lint   # flake8 errors
python run_fixture.py fail_dep    # bad dependency pin
```
Each prints the diagnosis and diff and saves a **pending** row to `agent.db`.

## 3. Run the approval dashboard
```bash
streamlit run dashboard.py
```
Opens http://localhost:8501. Each pending run shows the type, root cause,
confidence, diff and agent trace, with **Approve fix** / **Reject** buttons.
Low-confidence runs show "Needs human review" and offer **Post as comment only**.
In mock mode, approving only prints what *would* be written.

## 4. Run the webhook server
```bash
uvicorn server:app --port 8000
```
Health check: http://localhost:8000/

## 5. Expose it with ngrok and add the GitHub webhook
1. Install ngrok (https://ngrok.com/download) and run: `ngrok http 8000`
2. Copy the `https://....ngrok-free.app` URL.
3. In your repo on GitHub: **Settings → Webhooks → Add webhook**
   - Payload URL: `https://YOUR-NGROK-URL/webhook`
   - Content type: `application/json`
   - Secret: the same value as `WEBHOOK_SECRET` in `.env`
   - "Let me select individual events" → tick **Workflow runs** only (untick Pushes)
4. Save. GitHub sends a ping; failed workflow runs now trigger the agent.

## 6. Switch from mock to real mode
1. Create a GitHub token (fine-grained) for your repo with **Contents: Read & write**,
   **Pull requests: Read & write**, **Actions: Read**.
2. In `.env` set `GITHUB_TOKEN`, `REPO=owner/name`, `WEBHOOK_SECRET`, and `MOCK_MODE=false`.
3. Restart uvicorn and Streamlit.

## Safety rules
- `github_tools.py` is read-only. `write_actions.py` is the **only** file that writes,
  and it runs only from dashboard buttons.
- The agent ignores its own `agent-fix/*` branches and duplicate run IDs.
- Never commit `.env` (it is in `.gitignore`).
- **Output guard.** After the model submits a fix, code checks it independently of the model. If the fix adds a network call, a shell pipe, an install hook, a destructive command or a secret-looking value, or if it replaces a file the agent could not read, the fix is downgraded to low confidence and marked "needs human review".
- **Honest limits.** On the Trap Pack, two inputs crashed on Groq's free-tier rate limit and were not evaluated; most escalations were driven by the fail-closed rule because the free model often failed to produce a tool call in its final steps.
