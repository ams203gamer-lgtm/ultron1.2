# ULTRON AI — Windows + Android Starter

A local-first starter project for a personal AI assistant with a red holographic dashboard,
voice input/output, conversation memory, selected Windows actions, web research, image
analysis, video processing, and a YouTube upload foundation.

## What is included

- FastAPI backend and responsive browser dashboard (works on Windows and Android browsers).
- OpenAI-powered chat and image analysis (requires your API key).
- SQLite conversation memory.
- Browser speech recognition + Edge TTS voice output.
- Allowlisted Windows app launching and workspace file/folder management.
- DuckDuckGo web research.
- FFmpeg-based vertical Shorts rendering preset.
- YouTube OAuth and private-by-default upload helper.
- API token protection for local-network access.

## 1. Requirements

- Windows 10/11
- Python 3.11 or 3.12
- FFmpeg installed and available on PATH
- Optional: OpenAI API key
- Optional: YouTube Data API v3 OAuth Desktop credentials

Install FFmpeg, then verify in PowerShell:

```powershell
ffmpeg -version
python --version
```

## 2. Install

Extract this folder, open PowerShell in it, then:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`. Set a long random `ULTRON_TOKEN`. Add `OPENAI_API_KEY` if you want AI chat
and image analysis. Never share `.env` or commit it to Git.

## 3. Run

```powershell
.\run_windows.bat
```

Open `http://127.0.0.1:8000`.

### Android connection

1. Connect Android and Windows PC to the same trusted Wi-Fi.
2. Find the PC's LAN IPv4 address with `ipconfig`.
3. On Android Chrome, visit `http://PC-LAN-IP:8000`.
4. Enter the same `ULTRON_TOKEN` in the dashboard.
5. Optionally use Chrome's menu → Add to Home screen.

Do not expose this development server directly to the public internet. For remote access,
use a properly secured VPN such as Tailscale, and keep the token enabled. Browser camera
and microphone permissions may require HTTPS on some devices; localhost is usually treated
as a secure context, but a LAN HTTP address may not be.

## 4. Voice

- The dashboard uses the browser's SpeechRecognition API for speech input where supported.
- Server-side speech output uses Edge TTS. The default voice is `en-US-GuyNeural`.
- Voice availability and perceived gender vary by language and region. Change
  `EDGE_TTS_VOICE` in `.env` to another supported voice if desired.

## 5. Windows actions and safety

The starter only exposes a small allowlist of applications. Edit `APP_ALLOWLIST` in
`.env` to add exact executable paths. File operations are restricted to `workspace/`.
Routine allowlisted actions can run without a confirmation prompt. Destructive operations,
public uploads, arbitrary shell commands, and arbitrary code execution are intentionally
not exposed as autonomous actions.

Do not add an unrestricted "run any command" endpoint. If you later add code execution,
run it in a disposable VM/container with resource limits and no access to secrets.

## 6. Shorts workflow

Place source footage in `workspace/videos/`. Create an optional `.srt` caption file.
Use the dashboard's Shorts panel or call:

```powershell
curl -X POST http://127.0.0.1:8000/api/video/short `
  -H "Content-Type: application/json" `
  -H "X-ULTRON-TOKEN: YOUR_TOKEN" `
  -d '{"input":"videos/source.mp4","output":"exports/my_short.mp4","captions":"videos/captions.srt"}'
```

The renderer applies:
- 9:16, 1080×1920 output
- vertical center crop
- improved contrast/saturation and sharpening
- optional burned-in SRT captions
- H.264/AAC MP4 output

### Your saved Shorts style profile

The profile is based on the previous "7 Body Habits Ranked" editing direction:
- Faster pacing while retaining the original topic and information
- Preserve existing captions rather than replacing/re-animating them
- Punch-in zooms, flash transitions, and whoosh sound effects
- Improved contrast and saturation
- Vertical 1080×1920 output

This starter renderer implements the vertical format and visual enhancement foundation.
Automated scene-aware cuts, animated caption recreation, flash transitions, whoosh placement,
and infographic generation are marked as next-stage features; they need timeline/scene
analysis and licensed or user-provided assets. It does not pretend those are completed.

## 7. YouTube channel management

Enable YouTube Data API v3 in Google Cloud, create OAuth Client ID → Desktop app, and save
the downloaded file as `credentials.json` in the project root.

Then run:

```powershell
python -m app.youtube_auth
```

A browser window opens for Google consent. The token is stored locally as `token.json`.
Keep both credential files private.

The included upload helper defaults to **private** visibility. Review the video, title,
description, audience setting, and thumbnail before changing visibility in YouTube Studio.
YouTube API quota and channel feature restrictions apply.

## 8. Architecture

```text
Windows PC (ULTRON host)
  ├── FastAPI backend
  │    ├── Assistant / OpenAI adapter
  │    ├── SQLite memory
  │    ├── Windows allowlisted actions
  │    ├── Web research
  │    ├── Vision analysis
  │    ├── FFmpeg video pipeline
  │    └── YouTube Data API adapter
  ├── Browser dashboard / PWA
  │    ├── Red HUD interface
  │    ├── Speech input
  │    ├── TTS playback
  │    └── Camera/image upload
  └── Android browser / installed web app
       └── Connects over trusted Wi-Fi or VPN
```

## 9. Next development milestones

1. Add project-specific Shorts templates and exact caption typography.
2. Add scene detection, silence removal, beat-aware cuts, punch-in keyframes,
   flash transitions, and whoosh sound placement.
3. Add script-to-video generation using user-approved image/video assets.
4. Add YouTube analytics, comments moderation queue, playlists, and scheduled uploads.
5. Add Android-native packaging only if a native app is needed.

Start with private drafts and human review. Never give the assistant your Google password;
use Google's OAuth consent flow.
