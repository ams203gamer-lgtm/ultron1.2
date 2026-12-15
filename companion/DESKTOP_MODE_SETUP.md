# ULTRON Desktop Notch + Cursor Scan
The desktop notch is a small, always-on-top Windows window. It stays above other normal desktop apps and does not cover the whole screen.

## Install / update
Run in Windows PowerShell:
```powershell
irm https://raw.githubusercontent.com/ams203gamer-lgtm/ultron1.2/feature/desktop-notch-cursor-scan/companion/install_desktop_mode.ps1 | iex
```

The installer updates the voice helper packages on E:, adds the notch to the Windows Startup folder, and starts it. It preserves the existing server URL and DPAPI token files.

## Use
- The notch stays visible above normal app windows.
- Press **Ctrl + Alt + O** to hide or show it.
- Say **“ULTRON, scan”** while using the existing Agent Mode voice shortcut (Ctrl + Alt + Space, then say the command). ULTRON reads the UI Automation element under the mouse cursor and reports its name, type, window, and screen coordinates.
- Cursor scan is read-only. It does not click, type, or change the item.

## Notes
Windows UI Automation can identify accessible controls, text fields, buttons, and many window elements. Some games, canvas-rendered apps, video surfaces, and custom-drawn controls may not expose accessible names. The notch is an always-on-top window, not a full-screen overlay. Windows secure desktop/UAC screens are intentionally not inspected.
