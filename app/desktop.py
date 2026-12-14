"""Permissioned Windows desktop setup and command API for ULTRON."""
import os
import re
from pathlib import PureWindowsPath
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from .config import TOKEN
from .companion import enqueue_command, read_command

router = APIRouter(prefix="/api/desktop", tags=["desktop"])
TOOLS = {"vscode", "visual studio code", "pycharm", "intellij idea", "visual studio",
         "notepad++", "notepad", "cursor", "windsurf", "terminal", "powershell",
         "python", "node", "java", "rust", "mysql"}
def _auth(token):
    if not TOKEN: raise HTTPException(503, "Set ULTRON_TOKEN before using the API.")
    if token != TOKEN: raise HTTPException(401, "Invalid ULTRON token.")

class AccessSetup(BaseModel):
    folders: list[str] = Field(default_factory=list, max_length=20)
    tools: list[str] = Field(default_factory=list, max_length=30)

class DesktopApp(BaseModel):
    app: str = Field(min_length=1, max_length=80)

@router.post("/scan")
def scan(x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    return enqueue_command("scan_environment", {})

@router.post("/access")
def configure(req: AccessSetup, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    folders=[]
    for raw in req.folders:
        value=raw.strip()
        p=PureWindowsPath(value)
        if not re.match(r"^[A-Za-z]:\\", value) or ".." in p.parts or not p.is_absolute():
            raise HTTPException(400, "Use an absolute Windows folder path without '..'.")
        folders.append(str(p))
    tools=[]
    for raw in req.tools:
        name=raw.strip().lower()
        if name not in TOOLS: raise HTTPException(400, f"Unsupported tool: {name}")
        tools.append(name)
    if not folders: raise HTTPException(400, "Approve at least one folder before continuing.")
    return enqueue_command("configure_access", {"folders": folders, "tools": sorted(set(tools))})

@router.post("/open-app")
def open_approved(req: DesktopApp, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    return enqueue_command("open_approved_app", {"app": req.app.strip()})

@router.get("/command/{command_id}")
def command_status(command_id: str, x_ultron_token: str | None = Header(default=None)):
    _auth(x_ultron_token)
    result=read_command(command_id)
    if result is None: raise HTTPException(404, "Command not found.")
    return result
