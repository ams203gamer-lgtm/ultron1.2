from __future__ import annotations

import ctypes
import io
import logging
import os
import re
import sys
import threading
import time
import wave
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGES = ROOT / "voice_packages"
if PACKAGES.exists():
    sys.path.insert(0, str(PACKAGES))

import keyboard
import numpy as np
import pyperclip
import pyttsx3
import requests
import sounddevice as sd
import winsound
from faster_whisper import WhisperModel
from ultron_scan import describe_cursor_target, scan_cursor


SERVER = os.environ.get("ULTRON_SERVER", "").rstrip("/")
TOKEN = os.environ.get("ULTRON_TOKEN", "")
SAMPLE_RATE = 16000
CHANNELS = 1
MAX_SECONDS = 600
MAX_SAMPLES = SAMPLE_RATE * MAX_SECONDS
LOCAL_STT_MODEL = os.environ.get("ULTRON_LOCAL_STT_MODEL", "small")
_model_lock = threading.Lock()
_whisper_model: WhisperModel | None = None

logger = logging.getLogger("ultron.voice")
logger.setLevel(logging.INFO)
_handler = RotatingFileHandler(ROOT / "voice_companion.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logger.addHandler(_handler)

if not SERVER or not TOKEN:
    raise SystemExit("ULTRON voice companion needs ULTRON_SERVER and ULTRON_TOKEN from voice_companion.ps1.")

session = requests.Session()
session.headers.update({"X-ULTRON-TOKEN": TOKEN})


def beep(frequency: int = 760, duration: int = 90) -> None:
    try:
        winsound.Beep(frequency, duration)
    except Exception:
        pass


def message_box(message: str, title: str, confirm: bool = False) -> bool:
    flags = 0x00000030 | 0x00040000
    if confirm:
        flags |= 0x00000004 | 0x00000100  # Yes/No, default No
        return ctypes.windll.user32.MessageBoxW(None, message, title, flags) == 6
    ctypes.windll.user32.MessageBoxW(None, message, title, flags)
    return False


def foreground_window() -> int:
    return int(ctypes.windll.user32.GetForegroundWindow())


def focus_window(handle: int | None) -> None:
    if handle:
        try:
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(handle))
            time.sleep(0.18)
        except Exception:
            logger.exception("Could not restore the target application window.")


def make_wav(frames: list[np.ndarray]) -> bytes:
    samples = np.concatenate(frames, axis=0)
    audio = io.BytesIO()
    with wave.open(audio, "wb") as output:
        output.setnchannels(CHANNELS)
        output.setsampwidth(2)
        output.setframerate(SAMPLE_RATE)
        output.writeframes(samples.astype(np.int16, copy=False).tobytes())
    return audio.getvalue()


def copy_selected_text() -> tuple[str, str]:
    try:
        previous_clipboard = pyperclip.paste()
    except Exception:
        previous_clipboard = ""
    marker = "ULTRON_SELECTION_CAPTURE_" + str(time.time_ns())
    pyperclip.copy(marker)
    keyboard.send("ctrl+c")
    for _ in range(20):
        time.sleep(0.05)
        try:
            current = pyperclip.paste()
        except Exception:
            current = marker
        if current != marker and current.strip():
            return current, previous_clipboard
    try:
        pyperclip.copy(previous_clipboard)
    except Exception:
        pass
    raise RuntimeError("Select some text first, then press Ctrl+Shift+E.")


def restore_clipboard(value: str) -> None:
    try:
        pyperclip.copy(value)
    except Exception:
        logger.exception("Could not restore the previous clipboard contents.")


class VoiceCompanion:
    def __init__(self) -> None:
        self.state_lock = threading.RLock()
        self.frames_lock = threading.Lock()
        self.mode: str | None = None
        self.stream: sd.InputStream | None = None
        self.frames: list[np.ndarray] = []
        self.frame_count = 0
        self.limit_stop_requested = False
        self.target_window: int | None = None
        self.selected_text = ""
        self.previous_clipboard = ""
        self.busy = False

    def toggle(self, requested_mode: str) -> None:
        with self.state_lock:
            if self.busy:
                beep(420, 120)
                return
            active = self.mode
        if active == requested_mode:
            self.stop_recording()
        elif active is not None:
            beep(420, 120)
            message_box("ULTRON is already recording in " + active + " mode. Press that mode's shortcut again to finish it.", "ULTRON Voice")
        else:
            self.start_recording(requested_mode)

    def start_recording(self, mode: str) -> None:
        target = foreground_window()
        selected = ""
        previous_clipboard = ""
        selection_captured = False
        try:
            if mode == "edit":
                if not message_box(
                    "The selected text and your spoken editing instruction will be sent to ULTRON/Groq for rewriting. Continue?",
                    "ULTRON Voice Edit — Data Confirmation",
                    confirm=True,
                ):
                    return
                focus_window(target)
                selected, previous_clipboard = copy_selected_text()
                selection_captured = True
            with self.state_lock:
                if self.mode is not None or self.busy:
                    if selection_captured:
                        restore_clipboard(previous_clipboard)
                    return
                self.mode = mode
                self.target_window = target
                self.selected_text = selected
                self.previous_clipboard = previous_clipboard
                with self.frames_lock:
                    self.frames = []
                    self.frame_count = 0
                    self.limit_stop_requested = False
                self.stream = sd.InputStream(
                    samplerate=SAMPLE_RATE,
                    channels=CHANNELS,
                    dtype="int16",
                    blocksize=1024,
                    callback=self.audio_callback,
                )
                self.stream.start()
            beep(920, 100)
            label = {"dictate": "DICTATION", "edit": "VOICE EDIT", "agent": "AGENT MODE"}[mode]
            logger.info("%s recording started.", label)
        except Exception as exc:
            with self.state_lock:
                self.mode = None
                self.stream = None
            if mode == "edit" and selection_captured:
                restore_clipboard(previous_clipboard)
            logger.exception("Could not start microphone capture.")
            message_box("Could not start voice capture.\n\n" + str(exc) + "\n\nCheck Windows microphone permission and the default input device.", "ULTRON Voice")

    def audio_callback(self, indata, frames, time_info, status) -> None:
        if status:
            logger.warning("Audio input status: %s", status)
        should_stop = False
        with self.frames_lock:
            if self.mode is None:
                return
            if self.frame_count + frames > MAX_SAMPLES:
                if not self.limit_stop_requested:
                    self.limit_stop_requested = True
                    should_stop = True
            else:
                self.frames.append(indata.copy())
                self.frame_count += frames
        if should_stop:
            logger.info("Maximum recording duration reached; stopping capture.")
            threading.Thread(target=self.stop_recording, daemon=True).start()

    def stop_recording(self) -> None:
        with self.state_lock:
            mode = self.mode
            if mode is None:
                return
            self.mode = None
            stream = self.stream
            self.stream = None
            target = self.target_window
            selected = self.selected_text
            previous_clipboard = self.previous_clipboard
            self.target_window = None
            self.selected_text = ""
            self.previous_clipboard = ""
            with self.frames_lock:
                frames = self.frames
                self.frames = []
                self.frame_count = 0
                self.limit_stop_requested = False
            self.busy = True
        try:
            if stream is not None:
                stream.stop()
                stream.close()
        except Exception:
            logger.exception("Audio stream shutdown failed.")
        beep(620, 100)
        threading.Thread(
            target=self.process_recording,
            args=(mode, frames, target, selected, previous_clipboard),
            daemon=True,
        ).start()

    def transcribe(self, frames: list[np.ndarray]) -> str:
        global _whisper_model
        if not frames:
            raise RuntimeError("No audio was captured. Try speaking a little longer.")
        samples = np.concatenate(frames, axis=0).reshape(-1).astype(np.float32) / 32768.0
        with _model_lock:
            if _whisper_model is None:
                logger.info("Loading local Whisper model '%s'. The first start may download it to E:.", LOCAL_STT_MODEL)
                model_dir = ROOT / "models"
                model_dir.mkdir(parents=True, exist_ok=True)
                _whisper_model = WhisperModel(
                    LOCAL_STT_MODEL,
                    device="cpu",
                    compute_type="int8",
                    download_root=str(model_dir),
                )
            segments, info = _whisper_model.transcribe(
                samples,
                beam_size=5,
                vad_filter=True,
                condition_on_previous_text=False,
                temperature=0.0,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
        logger.info("Local Whisper transcription completed. Detected language: %s.", info.language)
        if not text:
            raise RuntimeError("I couldn't hear clear speech. Please try again.")
        return text

    def process_recording(
        self,
        mode: str,
        frames: list[np.ndarray],
        target: int | None,
        selected: str,
        previous_clipboard: str,
    ) -> None:
        try:
            logger.info("Sending audio for transcription (%s mode).", mode)
            transcript = self.transcribe(frames)
            logger.info("Transcription completed (%s mode).", mode)
            if mode == "dictate":
                self.paste_into_target(transcript, target)
                beep(1120, 140)
            elif mode == "edit":
                self.apply_voice_edit(transcript, selected, previous_clipboard, target)
            else:
                self.run_agent(transcript)
        except requests.HTTPError as exc:
            detail = ""
            try:
                detail = exc.response.json().get("detail", "")
            except Exception:
                pass
            logger.exception("Voice request failed.")
            if mode == "edit":
                restore_clipboard(previous_clipboard)
            message_box("ULTRON voice request failed.\n\n" + (detail or str(exc)), "ULTRON Voice")
        except Exception as exc:
            logger.exception("Voice task failed.")
            if mode == "edit":
                restore_clipboard(previous_clipboard)
            message_box("ULTRON voice task failed.\n\n" + str(exc), "ULTRON Voice")
        finally:
            with self.state_lock:
                self.busy = False

    def paste_into_target(self, text: str, target: int | None) -> None:
        focus_window(target)
        pyperclip.copy(text)
        time.sleep(0.12)
        keyboard.send("ctrl+v")
        logger.info("Dictated text pasted into the foreground application.")

    def apply_voice_edit(
        self,
        instruction: str,
        selected: str,
        previous_clipboard: str,
        target: int | None,
    ) -> None:
        response = session.post(
            SERVER + "/api/voice/edit",
            json={"selected_text": selected, "instruction": instruction},
            timeout=(10, 120),
        )
        response.raise_for_status()
        replacement = str(response.json().get("replacement", "")).strip()
        if not replacement:
            raise RuntimeError("ULTRON returned an empty text replacement.")
        preview = replacement[:2200]
        approved = message_box(
            "Replace the selected text with this version?\n\n" + preview
            + ("\n\n[Preview shortened]" if len(replacement) > len(preview) else ""),
            "ULTRON Voice Edit — Confirm Replacement",
            confirm=True,
        )
        if not approved:
            restore_clipboard(previous_clipboard)
            message_box("Voice edit cancelled. Your selected text was not changed.", "ULTRON Voice Edit")
            return
        focus_window(target)
        pyperclip.copy(replacement)
        time.sleep(0.12)
        keyboard.send("ctrl+v")
        time.sleep(0.25)
        restore_clipboard(previous_clipboard)
        message_box("Selected text replaced.", "ULTRON Voice Edit")
        logger.info("Voice edit applied after user confirmation.")

    def run_agent(self, transcript: str) -> None:
        normalized = transcript.strip()
        scan_match = re.fullmatch(r"(?:please\\s+)?(?:ultron[,\\s]+)?scan(?:\\s+(?:the\\s+)?(?:screen|cursor|this))?[.! ]*", normalized, flags=re.IGNORECASE)
        if scan_match:
            try:
                target = scan_cursor()
                self.speak(describe_cursor_target(target))
                logger.info("Cursor scan completed at (%s, %s): %s", target.x, target.y, target.name)
            except Exception as exc:
                logger.exception("Cursor scan failed.")
                self.speak("Sir, I couldn't identify the item under your cursor. " + str(exc)[:700])
            return
        app_match = re.match(
            r"^(?:please\s+)?(?:open|launch|start)\s+(?:the\s+)?(notepad|calculator|calc|file explorer|explorer)(?:\s+on\s+my\s+(?:windows\s+)?(?:laptop|pc|computer))?[.! ]*$",
            normalized,
            flags=re.IGNORECASE,
        )
        youtube_match = re.match(
            r"^(?:please\s+)?(?:open|go to|launch|visit)\s+(?:www\.)?youtube(?:\.com)?[.! ]*$",
            normalized,
            flags=re.IGNORECASE,
        )
        if app_match:
            requested = app_match.group(1).lower()
            app = "calc.exe" if requested in {"calculator", "calc"} else "explorer.exe" if requested in {"file explorer", "explorer"} else "notepad.exe"
            label = {"notepad.exe": "Notepad", "calc.exe": "Calculator", "explorer.exe": "File Explorer"}[app]
            if not message_box("Allow ULTRON to open " + label + " on this Windows PC?", "ULTRON Agent — Confirm Action", confirm=True):
                self.speak("Understood. I cancelled that action.")
                return
            queued = session.post(
                SERVER + "/api/companion/commands",
                json={"action": "open_app", "app": app},
                timeout=(10, 30),
            )
            queued.raise_for_status()
            self.wait_for_command(queued.json()["command_id"], label)
            return
        if youtube_match:
            if not message_box("Allow ULTRON to open YouTube in your Windows browser?", "ULTRON Agent — Confirm Action", confirm=True):
                self.speak("Understood. I cancelled that action.")
                return
            queued = session.post(
                SERVER + "/api/companion/commands",
                json={"action": "open_url", "url": "https://www.youtube.com/"},
                timeout=(10, 30),
            )
            queued.raise_for_status()
            self.wait_for_command(queued.json()["command_id"], "YouTube")
            return

        response = session.post(
            SERVER + "/api/chat",
            json={"message": normalized},
            timeout=(10, 120),
        )
        response.raise_for_status()
        reply = str(response.json().get("reply", "")).strip()
        if not reply:
            reply = "I couldn't prepare a response."
        self.speak(reply[:5000])

    def wait_for_command(self, command_id: str, label: str) -> None:
        deadline = time.time() + 45
        while time.time() < deadline:
            state = session.get(
                SERVER + "/api/companion/commands/" + command_id,
                timeout=(10, 20),
            )
            state.raise_for_status()
            data = state.json()
            if data.get("status") == "completed":
                message = data.get("message") or (label + " opened.")
                self.speak(message)
                return
            if data.get("status") == "failed":
                self.speak("I couldn't complete that action. " + str(data.get("message", "")))
                return
            time.sleep(1.5)
        self.speak("The request is still waiting for the Windows companion. Check that it is connected.")

    def speak(self, text: str) -> None:
        try:
            engine = pyttsx3.init("sapi5")
            voices = engine.getProperty("voices") or []
            preferred = next(
                (voice for voice in voices if any(word in voice.name.lower() for word in ("david", "mark", "male"))),
                None,
            )
            if preferred:
                engine.setProperty("voice", preferred.id)
            engine.setProperty("rate", 182)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception:
            logger.exception("Windows speech synthesis failed.")
            message_box(text[:2500], "ULTRON Agent Reply")


def main() -> None:
    mutex = ctypes.windll.kernel32.CreateMutexW(None, True, "Local\\ULTRONVoiceCompanion")
    if ctypes.windll.kernel32.GetLastError() == 183:
        logger.info("Voice companion is already running; exiting duplicate process.")
        return
    app = VoiceCompanion()
    keyboard.add_hotkey("ctrl+space", lambda: app.toggle("dictate"), suppress=True, trigger_on_release=True)
    keyboard.add_hotkey("ctrl+shift+e", lambda: app.toggle("edit"), suppress=True, trigger_on_release=True)
    keyboard.add_hotkey("ctrl+alt+space", lambda: app.toggle("agent"), suppress=True, trigger_on_release=True)
    logger.info("Voice companion ready. Ctrl+Space=Dictate, Ctrl+Shift+E=Edit, Ctrl+Alt+Space=Agent.")
    beep(1000, 120)
    try:
        keyboard.wait()
    except KeyboardInterrupt:
        logger.info("Voice companion stopped.")
    finally:
        keyboard.unhook_all()
        ctypes.windll.kernel32.ReleaseMutex(mutex)
        ctypes.windll.kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
