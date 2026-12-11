import subprocess
from pathlib import Path
from .config import WORKSPACE
from .actions import safe_workspace_path

SHORTS_STYLE = {
    "aspect": "9:16",
    "width": 1080,
    "height": 1920,
    "fps": 30,
    "contrast": 1.12,
    "saturation": 1.18,
    "preserve_existing_captions": True,
    "notes": "Faster pacing; punch-ins, flash transitions and whoosh SFX are next-stage timeline effects."
}

def render_short(input_rel: str, output_rel: str, captions_rel: str | None = None):
    source = safe_workspace_path(input_rel)
    output = safe_workspace_path(output_rel)
    if not source.is_file():
        raise ValueError("Input video not found inside workspace.")
    if source.suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm"}:
        raise ValueError("Unsupported input video format.")
    output.parent.mkdir(parents=True, exist_ok=True)

    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        "eq=contrast=1.12:saturation=1.18,"
        "unsharp=5:5:0.7:3:3:0.3,"
        "fps=30"
    )
    if captions_rel:
        captions = safe_workspace_path(captions_rel)
        if not captions.is_file() or captions.suffix.lower() != ".srt":
            raise ValueError("Captions must be an existing .srt file inside workspace.")
        # FFmpeg subtitles filter path escaping for Windows drive/colon/backslashes.
        cap_path = str(captions).replace("\\", "/").replace(":", r"\\:")
        vf += f",subtitles='{cap_path}'"

    cmd = [
        "ffmpeg", "-y", "-i", str(source),
        "-vf", vf, "-c:v", "libx264", "-preset", "medium",
        "-crf", "19", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(output)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if result.returncode != 0:
        raise RuntimeError("FFmpeg failed: " + result.stderr[-1800:])
    return {
        "ok": True,
        "output": str(output.relative_to(WORKSPACE)),
        "style": SHORTS_STYLE
    }
