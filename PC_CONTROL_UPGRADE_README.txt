ULTRON PC CONTROL UPGRADE

This backend upgrade adds safe file management inside the ULTRON workspace and an allowlisted app launcher.

INSTALL
1. Stop ULTRON (Ctrl+C).
2. Back up your current app/main.py and app/actions.py.
3. Copy the app folder from this package into your existing project folder and merge/replace files.
4. IMPORTANT: Your existing app/config.py and app/assistant.py are NOT included and must remain unchanged.
5. Ensure your .env has APP_ALLOWLIST=notepad.exe,calc.exe,explorer.exe (add other trusted executable names only if needed).
6. Restart with .\run_windows.bat.

SAFETY BOUNDARIES
- File operations are restricted to the project's workspace folder. They cannot browse or modify arbitrary Windows folders.
- Delete, move, copy, and rename endpoints require an explicit confirm=true after showing a preview.
- Copy/move refuse to overwrite existing destinations.
- Apps must be on APP_ALLOWLIST; no arbitrary shell commands are executed.
- This does not store, read, or type Windows passwords. Windows/UAC authentication remains under your control. Use Windows Credential Manager for supported app credentials; ULTRON should never ask you to send it a password.

API routes added: /api/pc/rename, /api/pc/copy, /api/pc/move, /api/pc/delete. Existing /api/action/open-app and /api/files routes remain.

NOTE
This is a backend capability layer, not yet natural-language autonomous orchestration. The chat assistant still needs a controlled intent/router layer before it can translate free-form requests into these endpoints. Do not describe it as full unrestricted laptop control.
