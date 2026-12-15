from __future__ import annotations

import ctypes
import logging
import os
import queue
import threading
import tkinter as tk
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
logging.basicConfig(
    filename=ROOT / "desktop_notch.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

BG = "#11151d"
PANEL = "#171d28"
RED = "#ff2948"
TEXT = "#f5f7fb"
MUTED = "#a7b0c0"
SERVER = os.environ.get("ULTRON_SERVER", "").rstrip("/")
TOKEN = os.environ.get("ULTRON_TOKEN", "")


class UltronNotch:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("ULTRON Desktop Assistant")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.96)
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()
        self.collapsed = True
        self.visible = True
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.busy = False
        self.thinking = False
        self.think_dots = 0

        self.outer = tk.Frame(self.root, bg=BG, highlightbackground="#75404c", highlightthickness=1, bd=0)
        self.outer.pack(fill="both", expand=True)

        top = tk.Frame(self.outer, bg=BG, height=58)
        top.pack(fill="x")
        top.pack_propagate(False)
        tk.Label(top, text="●", fg=RED, bg=BG, font=("Segoe UI", 13)).pack(side="left", padx=(17, 9))

        title_box = tk.Frame(top, bg=BG)
        title_box.pack(side="left", fill="y")
        tk.Label(title_box, text="ULTRON", fg=TEXT, bg=BG, font=("Segoe UI Semibold", 10)).pack(anchor="w", pady=(10, 0))
        self.status = tk.Label(title_box, text="DESKTOP COMPANION  •  READY", fg=MUTED, bg=BG, font=("Segoe UI", 7))
        self.status.pack(anchor="w")

        tk.Label(top, text="VOICE  •  CTRL + ALT + SPACE", fg=MUTED, bg=BG, font=("Segoe UI", 7)).pack(side="right", padx=(5, 16))
        self.expand_button = tk.Button(
            top, text="⌄", command=self.toggle_expanded, bg=PANEL, fg=TEXT,
            activebackground="#283243", activeforeground=TEXT, relief="flat",
            bd=0, font=("Segoe UI", 13), cursor="hand2", width=3,
        )
        self.expand_button.pack(side="right", padx=8)

        self.body = tk.Frame(self.outer, bg=BG, padx=14, pady=(0, 13))
        self.reply = tk.Label(
            self.body, text="Good to see you, Sir. Type a command or question below.",
            fg=TEXT, bg=PANEL, justify="left", anchor="nw", wraplength=560,
            padx=13, pady=11, font=("Segoe UI", 9),
        )
        self.reply.pack(fill="both", expand=True, pady=(0, 10))

        compose = tk.Frame(self.body, bg=PANEL, highlightbackground="#394657", highlightthickness=1, padx=8, pady=6)
        compose.pack(fill="x")
        self.entry = tk.Entry(compose, bg=PANEL, fg=TEXT, insertbackground=RED, relief="flat", bd=0, font=("Segoe UI", 10))
        self.entry.pack(side="left", fill="x", expand=True, padx=(5, 8))
        self.entry.bind("<Return>", lambda _event: self.send_message())
        self.send_button = tk.Button(
            compose, text="SEND  ➤", command=self.send_message, bg=RED,
            fg="white", activebackground="#d91e3b", activeforeground="white",
            relief="flat", bd=0, padx=13, pady=7,
            font=("Segoe UI Semibold", 8), cursor="hand2",
        )
        self.send_button.pack(side="right")

        # A separate, always-visible floating control remains on screen when the notch is hidden.
        # It is a real button, not a keyboard shortcut or a Startup-menu shortcut.
        self.toggle_window = tk.Toplevel(self.root)
        self.toggle_window.overrideredirect(True)
        self.toggle_window.attributes("-topmost", True)
        self.toggle_window.configure(bg=BG)
        self.toggle_button = tk.Button(
            self.toggle_window, text="U", command=self.toggle_visibility,
            bg=RED, fg="white", activebackground="#d91e3b",
            activeforeground="white", relief="flat", bd=0,
            font=("Segoe UI Semibold", 12), cursor="hand2",
            width=3, height=1,
        )
        self.toggle_button.pack()
        self.position_windows()

        self.root.bind("<Escape>", lambda _event: self.collapse())
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(250, self.apply_windows_glass)
        self.root.after(100, self.process_events)
        self.root.after(1500, self.keep_on_top)

    def position_windows(self) -> None:
        width = 620
        x = max(0, (self.screen_w - width) // 2)
        self.root.geometry(f"{width}x58+{x}+10")
        self.toggle_window.geometry(f"48x42+{max(0, self.screen_w - 62)}+10")

    def apply_windows_glass(self) -> None:
        try:
            hwnd = self.root.winfo_id()
            value = ctypes.c_int(3)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(value), ctypes.sizeof(value))
            corner = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
        except Exception:
            logging.info("Native glass backdrop unavailable; using translucent fallback.")

    def keep_on_top(self) -> None:
        if self.visible:
            self.root.attributes("-topmost", True)
        self.toggle_window.attributes("-topmost", True)
        self.root.after(1500, self.keep_on_top)

    def toggle_expanded(self) -> None:
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.body.pack_forget()
            self.root.geometry(self._geometry(58))
            self.expand_button.config(text="⌄")
        else:
            self.body.pack(fill="both", expand=True)
            self.root.geometry(self._geometry(258))
            self.expand_button.config(text="⌃")
            self.entry.focus_set()

    def _geometry(self, height: int) -> str:
        width = 620
        return f"{width}x{height}+{(self.screen_w - width) // 2}+10"

    def collapse(self) -> None:
        if not self.collapsed:
            self.toggle_expanded()

    def toggle_visibility(self) -> None:
        if self.visible:
            self.root.withdraw()
            self.visible = False
            self.toggle_button.config(text="U", bg=RED)
        else:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.visible = True
            self.toggle_button.config(text="–", bg=PANEL)

    def process_events(self) -> None:
        try:
            while True:
                action, payload = self.events.get_nowait()
                if action == "reply":
                    self.reply.config(text=str(payload))
                    self.status.config(text="DESKTOP COMPANION  •  READY")
                    self.busy = False
                    self.thinking = False
                    self.send_button.config(state="normal", text="SEND  ➤")
                elif action == "error":
                    self.reply.config(text="I couldn't reach ULTRON. " + str(payload))
                    self.status.config(text="CONNECTION ERROR")
                    self.busy = False
                    self.thinking = False
                    self.send_button.config(state="normal", text="SEND  ➤")
        except queue.Empty:
            pass
        self.root.after(100, self.process_events)

    def send_message(self) -> None:
        message = self.entry.get().strip()
        if not message or self.busy:
            return
        if not SERVER or not TOKEN:
            self.reply.config(text="ULTRON connection settings are missing. Restart the desktop companion from its PowerShell launcher.")
            self.status.config(text="NOT CONNECTED")
            return
        self.busy = True
        self.entry.delete(0, "end")
        self.thinking = True
        self.think_dots = 0
        self.animate_thinking()
        self.status.config(text="PROCESSING REQUEST")
        self.send_button.config(state="disabled", text="WAIT…")
        threading.Thread(target=self.ask_ultron, args=(message,), daemon=True).start()

    def animate_thinking(self) -> None:
        if not self.thinking:
            return
        self.think_dots = (self.think_dots + 1) % 4
        self.reply.config(text="ULTRON is thinking" + "." * self.think_dots)
        self.root.after(420, self.animate_thinking)

    def ask_ultron(self, message: str) -> None:
        try:
            response = requests.post(
                SERVER + "/api/chat",
                json={"message": message},
                headers={"X-ULTRON-TOKEN": TOKEN},
                timeout=(10, 120),
            )
            response.raise_for_status()
            data = response.json()
            answer = str(data.get("reply", "")).strip() or "I couldn't prepare a response."
            self.events.put(("reply", answer[:6000]))
            logging.info("Desktop text chat completed.")
        except Exception as exc:
            logging.exception("Desktop text chat failed.")
            self.events.put(("error", str(exc)[:500]))

    def close(self) -> None:
        self.toggle_window.destroy()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    try:
        mutex = ctypes.windll.kernel32.CreateMutexW(None, True, "Local\\ULTRONDesktopNotch")
        if ctypes.windll.kernel32.GetLastError() == 183:
            raise SystemExit(0)
        UltronNotch().run()
    except Exception:
        logging.exception("ULTRON desktop notch failed to start.")
        raise
