# ULTRON Voice Modes for Windows

This is the first VoiceOS-inspired Windows layer. It adds system-wide dictation, selected-text voice editing, and a spoken Agent Mode while keeping the existing red-orb browser interface.

## Install

After the VoiceOS release is merged into `main`, open **Windows PowerShell** (not Command Prompt) and run:

```powershell
irm https://raw.githubusercontent.com/ams203gamer-lgtm/ultron1.2/main/companion/install_voice_mode.ps1 | iex
```

The installer uses the existing `E:\ULTRON-Companion\server.txt` and DPAPI-protected `token.dpapi`. It does not ask for the ULTRON token or Groq API key. Python 3.12 must be available as `py -3.12`.

Packages and the Whisper model are stored on **E:** to avoid filling the Windows C: drive. The first use downloads the local `small` Whisper model into `E:\ULTRON-Companion\models`; later transcriptions run locally on the PC.

## Shortcuts

Press a shortcut once to start recording; press the same shortcut again to stop.

| Shortcut | Mode | Behaviour |
| --- | --- | --- |
| Ctrl + Space | Dictation | Transcribes locally and pastes into the app that was active when recording began. |
| Ctrl + Shift + E | Voice Edit | Select text first. ULTRON asks before sending that selection and your spoken instruction to Groq; it shows a replacement preview and asks again before pasting. |
| Ctrl + Alt + Space | Agent Mode | Transcribes locally, then sends the recognized request to ULTRON. Opening Notepad, Calculator, File Explorer, or YouTube requires confirmation. Other requests receive a spoken answer. |

## Privacy and safety

- The microphone records only while a mode is active; the helper does not keep a background recording.
- Dictation audio is processed by local Whisper. Audio is not uploaded for transcription.
- Voice Edit sends selected text only after the data-confirmation prompt. Replacing text requires a separate preview confirmation.
- Agent Mode sends recognized text to the ULTRON server for a response. Allowlisted app and website actions require a confirmation prompt.
- The log contains status and error information, not audio or transcripts.
- The existing server and Windows app allowlists remain in force. This helper does not provide arbitrary shell execution or mouse/keyboard automation.

## Stop or disable

To stop the current voice helper, use Task Manager or run:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -like "*voice_companion.py*" -or $_.CommandLine -like "*voice_companion.ps1*" } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

To disable automatic start, remove the Startup shortcut:

```powershell
Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "ULTRON Voice Companion.lnk") -Force
```

## Current limits

This is a first release, not full VoiceOS parity. It supports dictation, rewriting selected text, simple allowlisted Agent actions, and spoken answers. It does not yet inspect the active app automatically, point at screen elements, type into arbitrary UI controls beyond pasting dictation/edit results, or automate multi-step workflows across connected apps.
