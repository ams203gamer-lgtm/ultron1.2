"""Authenticated desktop permission and file-operation API.

All local filesystem work is executed by the Windows companion, never by the cloud
server. The companion independently enforces approved roots and native approvals.
"""
import re
from pathlib import PureWindowsPath
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from .config import TOKEN
from .companion import enqueue_command, read_command

router = APIRouter(prefix="/api/desktop", tags=["desktop"])
TOOLS = {
    "vscode", "visual studio code", "pycharm", "intellij idea", "visual studio",
    "notepad++", "cursor", "windsurf", "python", "node", "java", "rust", "mysql",
}

def _auth(token):
    if not TOKEN:
        raise HTTPException(503, "Set ULTRON_TOKEN before using the API.")
    if token != TOKEN:
        raise HTTPException(401, "Invalid ULTRON token.")

class AccessSetup(BaseModel):
    folders: list[str] = Field(default_factory=list, max_length=20)
    tools: list[str] = Field(default_factory=list, max_length=30)

class DesktopApp(BaseModel):
    app: str = Field(min_length=1, max_length=80)

class FileRead(BaseModel):
    path: str = Field(min_length=3, max_length=1000)

class FileWrite(BaseModel):
    path: str = Field(min_length=3, max_length=1000)
    content: str = Field(max_length=500000)

class CodeRun(BaseModel):
    path: str = Field(min_length=3, max_length=1000)
    language: str = Field(min_length=2, max_length=20)

def _windows_path(raw: str) -> str:
    value = raw.strip()
    p = PureWindowsPath(value)
    unsafe_parts = any(part.rstrip(" .") in {".", "..", ""} or ":" in part for part in p.parts[1:])
    if (not re.match(r"^[A-Za-z]:\\", value) or len(p.parts) < 2 or not p.is_absolute()
            or unsafe_parts or "\x00" in value):
        raise HTTPException(400, "Use an absolute Windows path without '..'.")
    return str(p)

@router.post("/scan")
def scan(x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    return enqueue_command("scan_environment", {})

@router.post("/access")
def configure(req: AccessSetup, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    folders = [_windows_path(x) for x in req.folders]
    tools = []
    for raw in req.tools:
        name = raw.strip().lower()
        if name not in TOOLS:
            raise HTTPException(400, f"Unsupported tool: {name}")
        tools.append(name)
    if not folders:
        raise HTTPException(400, "Approve at least one folder before continuing.")
    return enqueue_command("configure_access", {"folders": folders, "tools": sorted(set(tools))})

@router.post("/open-app")
def open_approved(req: DesktopApp, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    name = req.app.strip().lower()
    if name not in TOOLS:
        raise HTTPException(400, "Unsupported tool.")
    return enqueue_command("open_approved_app", {"app": name})

@router.post("/file/read")
def read_approved_file(req: FileRead, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    return enqueue_command("read_approved_file", {"path": _windows_path(req.path)})

@router.post("/file/write")
def write_approved_file(req: FileWrite, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    return enqueue_command("write_approved_file", {
        "path": _windows_path(req.path), "content": req.content,
    })

@router.post("/code/run")
def run_approved_code(req: CodeRun, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    language = req.language.strip().lower()
    if language not in {"python", "javascript", "java"}:
        raise HTTPException(400, "Supported execution languages: Python, JavaScript, Java.")
    return enqueue_command("run_approved_code", {
        "path": _windows_path(req.path), "language": language,
    })

@router.get("/command/{command_id}")
def command_status(command_id: str, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    result = read_command(command_id, consume=True)
    if result is None:
        raise HTTPException(404, "Command not found.")
    return result
