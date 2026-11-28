"""Loads settings from the .env file so no secrets are hardcoded."""
import os
from dotenv import load_dotenv

load_dotenv()  # reads .env in the current folder (if it exists)

# --- LLM provider: Groq (free tier, OpenAI-compatible API) ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
# If this model name is rejected, pick a tool-calling model from console.groq.com/docs/models
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# --- GitHub ---
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
REPO = os.getenv("REPO", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
MOCK_MODE = os.getenv("MOCK_MODE", "true").strip().lower() == "true"

DB_PATH = os.getenv("DB_PATH", "agent.db")
FIXTURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

# In mock mode, run_fixture.py sets this to pick which fixture folder to read.
ACTIVE_FIXTURE = os.getenv("ACTIVE_FIXTURE", "fail_test")
