from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass


@dataclass
class CursorTarget:
    x: int
    y: int
    name: str
    control_type: str
    automation_id: str
    window_title: str


def scan_cursor() -> CursorTarget:
    """Describe the UI Automation element directly under the current mouse cursor."""
    point = wintypes.POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
        raise RuntimeError("Windows could not read the mouse cursor position.")

    try:
        from pywinauto import Desktop
        element = Desktop(backend="uia").from_point(point.x, point.y)
        info = element.element_info
        name = (info.name or "").strip()
        control_type = (info.control_type or "").strip()
        automation_id = (info.automation_id or "").strip()
        try:
            window = element.top_level_parent()
            window_title = (window.window_text() or "").strip()
        except Exception:
            window_title = ""

        if not name:
            name = control_type or "unnamed screen element"
        return CursorTarget(
            x=int(point.x),
            y=int(point.y),
            name=name[:240],
            control_type=control_type[:100],
            automation_id=automation_id[:160],
            window_title=window_title[:240],
        )
    except Exception as exc:
        raise RuntimeError(
            "I can read your cursor position, but Windows UI Automation could not identify "
            "the item under it. Try pointing directly at a button, icon, text field, or window. "
            f"Details: {exc}"
        ) from exc


def describe_cursor_target(target: CursorTarget) -> str:
    details = [f"Sir, your cursor is at screen position {target.x}, {target.y}."]
    details.append(f"It is pointing at {target.name}.")
    if target.control_type:
        details.append(f"Element type: {target.control_type}.")
    if target.window_title:
        details.append(f"Window: {target.window_title}.")
    if target.automation_id:
        details.append(f"Automation ID: {target.automation_id}.")
    return " ".join(details)
