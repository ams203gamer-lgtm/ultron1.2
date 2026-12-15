from __future__ import annotations

import ctypes
import logging
import tkinter as tk
from pathlib import Path

import keyboard

ROOT = Path(__file__).resolve().parent
logging.basicConfig(
    filename=ROOT / "desktop_notch.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

BG = "#09090d"
RED = "#ff2948"
TEXT = "#f4f4f7"
MUTED = "#a5a5b2"


class UltronNotch:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("ULTRON Desktop Notch")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=BG)
        self.root.geometry("520x48+0+8")
        self.root.resizable(False, False)

        screen_w = self.root.winfo_screenwidth()
        self.root.geometry(f"520x48+{(screen_w - 520) // 2}+8")

        outer = tk.Frame(self.root, bg=BG, highlightbackground=RED, highlightthickness=1)
        outer.pack(fill="both", expand=True)
        self.dot = tk.Label(outer, text="●", fg=RED, bg=BG, font=("Segoe UI", 11))
        self.dot.pack(side="left", padx=(14, 7))
        self.status = tk.Label(
            outer, text="ULTRON  •  DESKTOP COMPANION ONLINE",
            fg=TEXT, bg=BG, font=("Segoe UI Semibold", 9),
        )
        self.status.pack(side="left", padx=4)
        self.hint = tk.Label(
            outer, text="Ctrl+Alt+O  HIDE / SHOW",
            fg=MUTED, bg=BG, font=("Segoe UI", 8),
        )
        self.hint.pack(side="right", padx=14)

        self.root.bind("<Button-1>", self._clicked)
        self.root.bind("<Escape>", lambda _event: self.hide())
        self.visible = True
        keyboard.add_hotkey("ctrl+alt+o", self.toggle, suppress=False, trigger_on_release=True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(250, self._keep_on_top)

    def _keep_on_top(self) -> None:
        if self.visible:
            self.root.attributes("-topmost", True)
        self.root.after(1500, self._keep_on_top)

    def _clicked(self, _event=None) -> None:
        self.status.config(text="ULTRON  •  READY FOR VOICE COMMANDS")

    def hide(self) -> None:
        self.root.withdraw()
        self.visible = False

    def show(self) -> None:
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.visible = True

    def toggle(self) -> None:
        self.root.after(0, self.show if not self.visible else self.hide)

    def close(self) -> None:
        keyboard.unhook_all()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    # Prevent multiple notch windows.
    mutex = ctypes.windll.kernel32.CreateMutexW(None, True, "Local\\ULTRONDesktopNotch")
    if ctypes.windll.kernel32.GetLastError() == 183:
        raise SystemExit(0)
    UltronNotch().run()
