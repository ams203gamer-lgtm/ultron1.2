from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from .config import YOUTUBE_CLIENT_SECRETS, YOUTUBE_TOKEN_FILE, WORKSPACE
from .actions import safe_workspace_path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]

def get_youtube_service():
    creds = None
    if YOUTUBE_TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(YOUTUBE_TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if not YOUTUBE_CLIENT_SECRETS.exists():
            raise FileNotFoundError("Add Google OAuth Desktop credentials as credentials.json.")
        flow = InstalledAppFlow.from_client_secrets_file(str(YOUTUBE_CLIENT_SECRETS), SCOPES)
        creds = flow.run_local_server(port=0)
        YOUTUBE_TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)

def upload_private(video_rel: str, title: str, description: str, tags=None):
    video = safe_workspace_path(video_rel)
    if not video.is_file():
        raise FileNotFoundError("Video not found inside workspace.")
    youtube = get_youtube_service()
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": (tags or [])[:20],
            "categoryId": "22"
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False
        }
    }
    media = MediaFileUpload(str(video), chunksize=-1, resumable=True)
    response = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media
    ).execute()
    return {"ok": True, "video_id": response.get("id"),
            "privacy": response.get("status", {}).get("privacyStatus")}
