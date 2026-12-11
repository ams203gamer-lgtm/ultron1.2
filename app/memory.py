import sqlite3
from datetime import datetime, timezone
from .config import DB_PATH

def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )''')

def add_message(role: str, content: str):
    with connect() as db:
        db.execute(
            "INSERT INTO messages(role, content, created_at) VALUES(?,?,?)",
            (role, content[:20000], datetime.now(timezone.utc).isoformat())
        )

def recent_messages(limit: int = 12):
    with connect() as db:
        rows = db.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in reversed(rows)]

def clear_memory():
    with connect() as db:
        db.execute("DELETE FROM messages")
