"""Bounded self-healing for recoverable ULTRON runtime failures.

This module deliberately does not rewrite source code, install packages, change
permissions, or execute model-generated repair commands. It only retries
transient provider/network failures and repairs a missing workspace directory.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Callable, TypeVar

from .config import DB_PATH, GROQ_API_KEY, TOKEN, WORKSPACE

T = TypeVar("T")


def is_transient_error(exc: Exception) -> bool:
    """Return true only for errors that may succeed unchanged on retry."""
    status = getattr(exc, "status_code", None)
    if status in {408, 409, 425, 429, 500, 502, 503, 504}:
        return True
    name = type(exc).__name__.lower()
    if any(word in name for word in ("timeout", "connection", "ratelimit", "internalserver")):
        return True
    return isinstance(exc, (TimeoutError, ConnectionError))


def retry_transient(
    operation: Callable[[], T],
    *,
    attempts: int = 3,
    delay_seconds: float = 0.6,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Retry a transient operation a small, bounded number of times."""
    if attempts < 1 or attempts > 3:
        raise ValueError("attempts must be between 1 and 3")
    for attempt in range(attempts):
        try:
            return operation()
        except Exception as exc:
            if not is_transient_error(exc) or attempt == attempts - 1:
                raise
            sleep(delay_seconds * (attempt + 1))
    raise RuntimeError("Unreachable retry state")


def health_report(repair: bool = False) -> dict:
    """Inspect core dependencies and perform only a harmless workspace repair."""
    repairs: list[str] = []
    checks: dict[str, dict] = {}

    try:
        if not WORKSPACE.exists() and repair:
            WORKSPACE.mkdir(parents=True, exist_ok=True)
            repairs.append("Recreated missing workspace directory.")
        checks["workspace"] = {
            "ok": WORKSPACE.is_dir(),
            "detail": "available" if WORKSPACE.is_dir() else "missing",
        }
    except OSError as exc:
        checks["workspace"] = {"ok": False, "detail": str(exc)}

    try:
        if Path(DB_PATH).exists():
            with sqlite3.connect(DB_PATH, timeout=3) as db:
                result = db.execute("PRAGMA quick_check").fetchone()[0]
            checks["memory_database"] = {
                "ok": result == "ok",
                "detail": "healthy" if result == "ok" else str(result),
            }
        else:
            checks["memory_database"] = {
                "ok": True,
                "detail": "not created yet; initialized on startup",
            }
    except (sqlite3.Error, OSError) as exc:
        checks["memory_database"] = {"ok": False, "detail": str(exc)}

    checks["ai_provider"] = {
        "ok": bool(GROQ_API_KEY),
        "detail": "configured" if GROQ_API_KEY else "GROQ_API_KEY missing",
    }
    checks["authentication"] = {
        "ok": bool(TOKEN),
        "detail": "configured" if TOKEN else "ULTRON_TOKEN missing",
    }

    healthy = all(item["ok"] for item in checks.values())
    return {
        "status": "healthy" if healthy else "degraded",
        "self_healing": True,
        "checks": checks,
        "repairs": repairs,
        "repair_scope": "transient retries and missing workspace directory only",
    }
