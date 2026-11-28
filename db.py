"""SQLite storage for agent runs (built-in sqlite3, no extra packages)."""
import json
import sqlite3
from datetime import datetime, timezone

import config


def _connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row  # rows behave like dicts
    return conn


def init_db():
    """Create the runs table if it does not exist yet."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT UNIQUE,
                repo TEXT,
                branch TEXT,
                pr_number INTEGER,
                failure_type TEXT,
                root_cause TEXT,
                file_path TEXT,
                original_content TEXT,
                new_content TEXT,
                confidence TEXT,
                trace TEXT,
                status TEXT,
                result_url TEXT,
                created_at TEXT
            )
            """
        )


def run_exists(run_id) -> bool:
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM runs WHERE run_id = ?", (str(run_id),)).fetchone()
        return row is not None


def save_run(run: dict):
    """Insert (or replace) a run. `trace` may be a list; it is stored as JSON."""
    init_db()
    with _connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO runs (run_id, repo, branch, pr_number, failure_type,
                root_cause, file_path, original_content, new_content, confidence,
                trace, status, result_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(run.get("run_id")),
                run.get("repo"),
                run.get("branch"),
                run.get("pr_number"),
                run.get("failure_type"),
                run.get("root_cause"),
                run.get("file_path"),
                run.get("original_content"),
                run.get("new_content"),
                run.get("confidence"),
                json.dumps(run.get("trace", [])),
                run.get("status", "pending"),
                run.get("result_url"),
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )


def _rows_to_dicts(rows):
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["trace"] = json.loads(d.get("trace") or "[]")
        except json.JSONDecodeError:
            d["trace"] = []
        out.append(d)
    return out


def get_pending():
    init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM runs WHERE status = 'pending' ORDER BY id DESC"
        ).fetchall()
    return _rows_to_dicts(rows)


def get_all():
    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM runs ORDER BY id DESC").fetchall()
    return _rows_to_dicts(rows)


def update_status(row_id: int, status: str, result_url: str | None = None):
    with _connect() as conn:
        conn.execute(
            "UPDATE runs SET status = ?, result_url = COALESCE(?, result_url) WHERE id = ?",
            (status, result_url, row_id),
        )
