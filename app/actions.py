import os
import shutil
import subprocess
from pathlib import Path
from .config import WORKSPACE, app_allowlist

def safe_workspace_path(relative: str) -> Path:
    candidate = (WORKSPACE / relative).resolve()
    if candidate != WORKSPACE and WORKSPACE not in candidate.parents:
        raise ValueError("For safety, file operations are limited to the ULTRON workspace.")
    return candidate

def open_app(app_name: str):
    name = Path(app_name).name.lower()
    allowed = app_allowlist()
    if name not in allowed:
        raise ValueError(f"{name} is not allowed. Add its executable name to APP_ALLOWLIST in .env.")
    subprocess.Popen([name], shell=False)
    return {"ok": True, "message": f"Started {name}"}

def list_workspace(relative: str = "."):
    folder = safe_workspace_path(relative)
    if not folder.exists() or not folder.is_dir():
        raise ValueError("Folder does not exist inside the ULTRON workspace.")
    return [{"name": x.name, "path": str(x.relative_to(WORKSPACE)),
             "type": "folder" if x.is_dir() else "file",
             "size": x.stat().st_size if x.is_file() else None}
            for x in sorted(folder.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))]

def create_folder(relative: str):
    folder = safe_workspace_path(relative)
    folder.mkdir(parents=True, exist_ok=True)
    return {"ok": True, "path": str(folder.relative_to(WORKSPACE))}

def rename_item(source: str, new_name: str, confirm: bool = False):
    src = safe_workspace_path(source)
    if not src.exists() or src == WORKSPACE:
        raise ValueError("Source item was not found.")
    if not new_name or Path(new_name).name != new_name or new_name in {'.','..'}:
        raise ValueError("Enter a simple new file or folder name, not a path.")
    dest = src.with_name(new_name)
    if dest.exists():
        raise ValueError("An item with that name already exists.")
    if not confirm:
        return {"confirmation_required": True, "summary": f"Rename {src.name} to {new_name}"}
    src.rename(dest)
    return {"ok": True, "path": str(dest.relative_to(WORKSPACE))}

def copy_item(source: str, destination: str, confirm: bool = False):
    src, dest = safe_workspace_path(source), safe_workspace_path(destination)
    if not src.exists() or src == WORKSPACE:
        raise ValueError("Source item was not found.")
    if dest.exists():
        raise ValueError("Destination already exists; overwrite is not supported.")
    if not confirm:
        return {"confirmation_required": True, "summary": f"Copy {src.name} to {dest}"}
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest) if src.is_dir() else shutil.copy2(src, dest)
    return {"ok": True, "path": str(dest.relative_to(WORKSPACE))}

def move_item(source: str, destination: str, confirm: bool = False):
    src, dest = safe_workspace_path(source), safe_workspace_path(destination)
    if not src.exists() or src == WORKSPACE:
        raise ValueError("Source item was not found.")
    if dest.exists():
        raise ValueError("Destination already exists; overwrite is not supported.")
    if not confirm:
        return {"confirmation_required": True, "summary": f"Move {src.name} to {dest}"}
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))
    return {"ok": True, "path": str(dest.relative_to(WORKSPACE))}

def delete_item(relative: str, confirm: bool = False):
    target = safe_workspace_path(relative)
    if not target.exists() or target == WORKSPACE:
        raise ValueError("Item was not found or cannot be deleted.")
    if not confirm:
        return {"confirmation_required": True, "summary": f"Permanently delete {target.name}"}
    shutil.rmtree(target) if target.is_dir() else target.unlink()
    return {"ok": True, "deleted": relative}
