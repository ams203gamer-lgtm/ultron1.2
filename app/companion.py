import json
import sqlite3
import uuid
from datetime import datetime, timezone
from .config import DB_PATH, app_allowlist

def _connect():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    return db

def _now():
    return datetime.now(timezone.utc).isoformat()

def _init():
    with _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS companion_commands (
            id TEXT PRIMARY KEY, action TEXT NOT NULL, payload TEXT NOT NULL,
            status TEXT NOT NULL, message TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")

def enqueue_command(action: str, payload: dict):
    _init()
    if action == "open_app":
        app = str(payload.get("app", "")).strip().lower()
        if app not in app_allowlist():
            raise ValueError("That application is not in the server APP_ALLOWLIST.")
        payload = {"app": app}
    elif action == "scan_environment":
        payload = {}
    elif action == "configure_access":
        folders, tools = payload.get("folders", []), payload.get("tools", [])
        if not isinstance(folders, list) or not isinstance(tools, list) or not folders:
            raise ValueError("At least one approved folder is required.")
        payload = {"folders": [str(x) for x in folders[:20]], "tools": [str(x).lower() for x in tools[:30]]}
    elif action == "open_approved_app":
        app = str(payload.get("app", "")).strip().lower()
        allowed = {"vscode", "visual studio code", "pycharm", "intellij idea",
                   "visual studio", "notepad++", "cursor", "windsurf",
                   "python", "node", "java", "rust", "mysql"}
        if app not in allowed:
            raise ValueError("Unsupported approved application.")
        payload = {"app": app}
    elif action == "read_approved_file":
        path = str(payload.get("path", "")).strip()
        if not path or len(path) > 1000 or ".." in path.replace("/", "\\").split("\\"):
            raise ValueError("Invalid file path.")
        payload = {"path": path}
    elif action == "write_approved_file":
        path, content = str(payload.get("path", "")).strip(), payload.get("content", "")
        if not path or len(path) > 1000 or not isinstance(content, str) or len(content) > 500000:
            raise ValueError("Invalid file write request.")
        payload = {"path": path, "content": content}
    elif action == "run_approved_code":
        path, language = str(payload.get("path", "")).strip(), str(payload.get("language", "")).lower()
        if not path or len(path) > 1000 or language not in {"python", "javascript", "java"}:
            raise ValueError("Invalid code execution request.")
        payload = {"path": path, "language": language}
    elif action == "open_url":
        payload = {"url": str(payload.get("url", "")).strip()}
    elif action == "open_vscode":
        workspace = str(payload.get("workspace", "")).strip()
        shortcut = str(payload.get("shortcut", "")).strip()
        if workspace.lower() != r"e:\downloads\test".lower():
            raise ValueError("VS Code workspace is not authorized.")
        if shortcut.lower() != r"c:\users\hlcc\onedrive\desktop\visual studio code.lnk".lower():
            raise ValueError("VS Code shortcut does not match the configured shortcut.")
        payload = {"workspace": workspace, "shortcut": shortcut}
    else:
        raise ValueError("Unsupported companion action.")
    command_id = str(uuid.uuid4())
    now = _now()
    with _connect() as db:
        db.execute(
            "INSERT INTO companion_commands(id, action, payload, status, created_at, updated_at) VALUES(?,?,?,?,?,?)",
            (command_id, action, json.dumps(payload), "queued", now, now)
        )
    return {"command_id": command_id, "status": "queued"}

def claim_next_command():
    _init()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT id, action, payload FROM companion_commands WHERE status='queued' ORDER BY created_at LIMIT 1"
        ).fetchone()
        if row is None:
            db.commit()
            return None
        now = _now()
        db.execute("UPDATE companion_commands SET status='running', updated_at=? WHERE id=? AND status='queued'",
                   (now, row["id"]))
        db.commit()
        return {"id": row["id"], "action": row["action"], "payload": json.loads(row["payload"])}

def finish_command(command_id: str, status: str, message: str):
    _init()
    with _connect() as db:
        cur = db.execute(
            "UPDATE companion_commands SET status=?, message=?, updated_at=? WHERE id=? AND status='running'",
            (status, message[:500000], _now(), command_id)
        )
        if cur.rowcount != 1:
            return None
    return read_command(command_id)

def read_command(command_id: str, consume: bool = False):
    _init()
    with _connect() as db:
        row = db.execute(
            "SELECT id, action, status, message, created_at, updated_at FROM companion_commands WHERE id=?",
            (command_id,)
        ).fetchone()
        if row and consume and row["action"] == "read_approved_file":
            # Deliver local file contents once, then erase the stored result from the queue.
            db.execute("UPDATE companion_commands SET message='' WHERE id=?", (command_id,))
    return dict(row) if row else None
