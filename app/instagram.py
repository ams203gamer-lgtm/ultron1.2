"""Meta Business Login OAuth callback and encrypted Instagram credential storage.

This module deliberately handles only the authorization handshake. Publishing and Insights
are separate API operations and must be enabled only after the connected account is verified.
"""
import os
import secrets
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, HttpUrl

from .config import DB_PATH

router = APIRouter()
META_APP_ID = os.getenv("META_APP_ID", "")
META_APP_SECRET = os.getenv("META_APP_SECRET", "")
META_LOGIN_CONFIG_ID = os.getenv("META_LOGIN_CONFIG_ID", "")
META_REDIRECT_URI = os.getenv("META_REDIRECT_URI", "")
META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v24.0")
META_TOKEN_ENCRYPTION_KEY = os.getenv("META_TOKEN_ENCRYPTION_KEY", "")
# Manually generated SUAT belongs in the hosting provider secret store, never Git.
META_INSTAGRAM_ACCESS_TOKEN = os.getenv("META_INSTAGRAM_ACCESS_TOKEN", "")
META_INSTAGRAM_ACCOUNT_ID = os.getenv("META_INSTAGRAM_ACCOUNT_ID", "")
META_SCOPES = os.getenv(
    "META_INSTAGRAM_SCOPES",
    "instagram_basic,instagram_content_publish,instagram_manage_insights"
)

def _fernet():
    if not META_TOKEN_ENCRYPTION_KEY:
        raise RuntimeError("META_TOKEN_ENCRYPTION_KEY is not configured.")
    try:
        return Fernet(META_TOKEN_ENCRYPTION_KEY.encode("ascii"))
    except Exception as exc:
        raise RuntimeError("META_TOKEN_ENCRYPTION_KEY must be a valid Fernet key.") from exc

def _db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_meta_db():
    with _db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS meta_oauth_states (
            state TEXT PRIMARY KEY, created_at INTEGER NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS meta_credentials (
            provider TEXT PRIMARY KEY, encrypted_token BLOB NOT NULL,
            token_type TEXT, expires_at INTEGER, connected_at INTEGER NOT NULL
        )""")

def _settings_ready():
    missing = [name for name, value in (
        ("META_APP_ID", META_APP_ID),
        ("META_APP_SECRET", META_APP_SECRET),
        ("META_LOGIN_CONFIG_ID", META_LOGIN_CONFIG_ID),
        ("META_REDIRECT_URI", META_REDIRECT_URI),
        ("META_TOKEN_ENCRYPTION_KEY", META_TOKEN_ENCRYPTION_KEY),
    ) if not value]
    if missing:
        raise HTTPException(503, "Meta connection is not configured. Missing: " + ", ".join(missing))

def _ultron_auth(x_ultron_token: str | None):
    from .config import TOKEN
    if not TOKEN or x_ultron_token != TOKEN:
        raise HTTPException(401, "Invalid ULTRON token.")

@router.get("/api/instagram/connect")
def instagram_connect(x_ultron_token: str | None = Header(default=None)):
    _ultron_auth(x_ultron_token)
    _settings_ready()
    init_meta_db()
    state = secrets.token_urlsafe(32)
    with _db() as db:
        db.execute("INSERT INTO meta_oauth_states(state, created_at) VALUES(?, ?)",
                   (state, int(time.time())))
        db.execute("DELETE FROM meta_oauth_states WHERE created_at < ?", (int(time.time()) - 900,))
    params = {
        "client_id": META_APP_ID,
        "redirect_uri": META_REDIRECT_URI,
        "response_type": "code",
        "config_id": META_LOGIN_CONFIG_ID,
        "state": state,
    }
    return RedirectResponse(
        "https://www.facebook.com/" + META_GRAPH_API_VERSION + "/dialog/oauth?" + urlencode(params),
        status_code=302
    )

def _exchange_code(code: str):
    params = urlencode({
        "client_id": META_APP_ID,
        "client_secret": META_APP_SECRET,
        "redirect_uri": META_REDIRECT_URI,
        "code": code,
    })
    url = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/oauth/access_token?{params}"
    req = Request(url, headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=20) as response:
            import json
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1000]
        raise ValueError(f"Meta token exchange failed (HTTP {exc.code}): {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise ValueError("Could not reach Meta to exchange the authorization code.") from exc
    if not payload.get("access_token"):
        raise ValueError("Meta did not return an access token.")
    return payload

@router.get("/api/instagram/callback", response_class=HTMLResponse)
def instagram_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
):
    init_meta_db()
    if error:
        return HTMLResponse(
            "<h2>Instagram connection was not completed</h2><p>" +
            (error_description or error).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") +
            "</p>", status_code=400
        )
    if not code or not state:
        raise HTTPException(400, "Missing OAuth code or state.")
    with _db() as db:
        row = db.execute("SELECT created_at FROM meta_oauth_states WHERE state=?", (state,)).fetchone()
        if not row or int(time.time()) - row["created_at"] > 900:
            raise HTTPException(400, "Invalid or expired OAuth state. Start the connection again.")
        db.execute("DELETE FROM meta_oauth_states WHERE state=?", (state,))
    try:
        _settings_ready()
        token_data = _exchange_code(code)
        encrypted = _fernet().encrypt(token_data["access_token"].encode("utf-8"))
        expires_in = token_data.get("expires_in")
        expires_at = int(time.time()) + int(expires_in) if expires_in else None
        with _db() as db:
            db.execute("""INSERT INTO meta_credentials(provider, encrypted_token, token_type, expires_at, connected_at)
                VALUES('instagram', ?, ?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET encrypted_token=excluded.encrypted_token,
                token_type=excluded.token_type, expires_at=excluded.expires_at,
                connected_at=excluded.connected_at""",
                (encrypted, token_data.get("token_type"), expires_at, int(time.time())))
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(502, str(exc)) from exc
    return HTMLResponse(
        "<h2>Instagram authorization received</h2>"
        "<p>ULTRON encrypted the returned credential. Close this tab and return to ULTRON "
        "to verify the connected account and permissions.</p>"
    )

@router.get("/api/instagram/status")
def instagram_status(x_ultron_token: str | None = Header(default=None)):
    _ultron_auth(x_ultron_token)
    init_meta_db()
    with _db() as db:
        row = db.execute("SELECT token_type, expires_at, connected_at FROM meta_credentials WHERE provider='instagram'").fetchone()
    if not row and not META_INSTAGRAM_ACCESS_TOKEN:
        return {"connected": False, "account": None}
    if META_INSTAGRAM_ACCESS_TOKEN:
        return {"connected": True, "credential_source": "render_environment_secret",
                "verified": False, "account": None,
                "note": "A token is configured. Run the verification endpoint before publishing."}
    return {"connected": True, "account": None, "token_type": row["token_type"],
            "expires_at": row["expires_at"], "connected_at": row["connected_at"],
            "note": "Credential is encrypted at rest. Account identity and granted permissions still need verification."}

@router.get("/api/instagram/verify")
def instagram_verify(x_ultron_token: str | None = Header(default=None)):
    """Verify basic read access to the configured professional Instagram account."""
    _ultron_auth(x_ultron_token)
    if not META_INSTAGRAM_ACCOUNT_ID:
        raise HTTPException(503, "Set META_INSTAGRAM_ACCOUNT_ID in the hosting environment.")
    try:
        token = get_instagram_access_token()
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    import json
    url = (f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/"
           f"{META_INSTAGRAM_ACCOUNT_ID}?fields=id,username")
    req = Request(url, headers={"Accept": "application/json",
                                "Authorization": f"Bearer {token}"})
    try:
        with urlopen(req, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1000]
        raise HTTPException(502, f"Meta account verification failed (HTTP {exc.code}): {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(502, "Could not reach Meta to verify the Instagram account.") from exc
    if str(payload.get("id", "")) != META_INSTAGRAM_ACCOUNT_ID or not payload.get("username"):
        raise HTTPException(502, "Meta returned an unexpected Instagram account response.")
    return {"verified": True, "account_id": payload["id"], "username": payload["username"],
            "note": "Basic account access verified. Publishing and Insights still need separate tests."}


class InstagramReelPublishRequest(BaseModel):
    video_url: HttpUrl
    caption: str = Field(default="", max_length=2200)
    share_to_feed: bool = True
    confirm: bool = False


def _graph_call(method: str, path: str, params: dict | None = None):
    """Call the configured Graph API host without ever putting the token in a URL."""
    import json
    from urllib.parse import urlencode

    token = get_instagram_access_token()
    url = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{path.lstrip('/')}"
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}"}
    data = None
    if method.upper() == "GET":
        query = dict(params or {})
        url += "?" + urlencode(query)
    else:
        data = urlencode(params or {}).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Do not echo request URLs or credentials in error responses.
        try:
            error = json.loads(exc.read().decode("utf-8", "replace"))
            message = error.get("error", {}).get("message", "Meta rejected the request.")
            code = error.get("error", {}).get("code")
            suffix = f" (Meta error {code})" if code is not None else ""
        except Exception:
            message, suffix = "Meta rejected the request.", ""
        raise HTTPException(502, f"{message}{suffix}") from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(502, "Could not reach Meta Graph API.") from exc
    if isinstance(payload, dict) and payload.get("error"):
        error = payload["error"]
        raise HTTPException(502, f"{error.get('message', 'Meta Graph API error.')} (Meta error {error.get('code', 'unknown')})")
    return payload


@router.post("/api/instagram/publish/reel")
def instagram_publish_reel(req: InstagramReelPublishRequest,
                           x_ultron_token: str | None = Header(default=None)):
    """Publish one Reel only after an explicit confirmation in the request body."""
    _ultron_auth(x_ultron_token)
    if not req.confirm:
        raise HTTPException(400, "Publishing is disabled until confirm=true is explicitly supplied.")
    if not META_INSTAGRAM_ACCOUNT_ID:
        raise HTTPException(503, "META_INSTAGRAM_ACCOUNT_ID is not configured.")
    # Step 1: create a Reel container. Meta must be able to fetch this public URL.
    container = _graph_call("POST", f"{META_INSTAGRAM_ACCOUNT_ID}/media", {
        "media_type": "REELS",
        "video_url": str(req.video_url),
        "caption": req.caption,
        "share_to_feed": "true" if req.share_to_feed else "false",
    })
    creation_id = container.get("id")
    if not creation_id:
        raise HTTPException(502, "Meta did not return a Reel container ID.")
    # Step 2: wait for Meta to finish processing before publishing.
    import time as _time
    deadline = _time.monotonic() + 180
    status = {}
    while _time.monotonic() < deadline:
        status = _graph_call("GET", str(creation_id), {"fields": "status_code,status"})
        code = status.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise HTTPException(502, f"Instagram Reel processing failed: {status.get('status', code)}")
        _time.sleep(5)
    else:
        raise HTTPException(504, "Instagram is still processing the Reel. No publish request was sent.")
    # Step 3: publish the completed container.
    published = _graph_call("POST", f"{META_INSTAGRAM_ACCOUNT_ID}/media_publish",
                            {"creation_id": creation_id})
    media_id = published.get("id")
    if not media_id:
        raise HTTPException(502, "Meta did not confirm a published media ID.")
    return {"published": True, "media_id": media_id, "container_id": creation_id,
            "account_id": META_INSTAGRAM_ACCOUNT_ID,
            "note": "Instagram confirmed that the Reel was published."}


@router.get("/api/instagram/insights")
def instagram_insights(
    period: str = Query(default="day", pattern="^(day|week|days_28|month|lifetime)$"),
    x_ultron_token: str | None = Header(default=None),
):
    """Read account-level insights; Meta may reject metrics unavailable to this account."""
    _ultron_auth(x_ultron_token)
    if not META_INSTAGRAM_ACCOUNT_ID:
        raise HTTPException(503, "META_INSTAGRAM_ACCOUNT_ID is not configured.")
    metrics = "reach,profile_views,follower_count,accounts_engaged,total_interactions,views"
    return _graph_call("GET", f"{META_INSTAGRAM_ACCOUNT_ID}/insights",
                       {"metric": metrics, "period": period})


@router.get("/api/instagram/publishing-limit")
def instagram_publishing_limit(x_ultron_token: str | None = Header(default=None)):
    _ultron_auth(x_ultron_token)
    if not META_INSTAGRAM_ACCOUNT_ID:
        raise HTTPException(503, "META_INSTAGRAM_ACCOUNT_ID is not configured.")
    return _graph_call("GET", f"{META_INSTAGRAM_ACCOUNT_ID}/content_publishing_limit", {})

def get_instagram_access_token():
    """Internal helper; never expose the decrypted token through an API response."""
    if META_INSTAGRAM_ACCESS_TOKEN:
        return META_INSTAGRAM_ACCESS_TOKEN
    init_meta_db()
    with _db() as db:
        row = db.execute("SELECT encrypted_token FROM meta_credentials WHERE provider='instagram'").fetchone()
    if not row:
        raise RuntimeError("Instagram is not connected.")
    try:
        return _fernet().decrypt(bytes(row["encrypted_token"])).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Cannot decrypt the stored Instagram credential; check the encryption key.") from exc
