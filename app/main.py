import base64
import tempfile
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import edge_tts
from openai import OpenAI
from .config import ROOT, TOKEN, OPENAI_API_KEY, OPENAI_MODEL, GROQ_VISION_MODEL, EDGE_TTS_VOICE, WORKSPACE
from .memory import init_db, recent_messages, clear_memory
from .assistant import chat
from .actions import open_app, list_workspace, create_folder, rename_item, copy_item, move_item, delete_item
from .research import search_web
from .video import render_short
from .youtube import upload_private

app = FastAPI(title="ULTRON AI", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")

@app.on_event("startup")
def startup():
    init_db()

def authorize(x_ultron_token: str | None):
    if not TOKEN:
        raise HTTPException(503, "Set ULTRON_TOKEN in .env before using the API.")
    if x_ultron_token != TOKEN:
        raise HTTPException(401, "Invalid ULTRON token.")

@app.get("/")
def home():
    return FileResponse(ROOT / "app" / "static" / "index.html")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)

class AppRequest(BaseModel):
    app: str

class FolderRequest(BaseModel):
    path: str

class FileOperationRequest(BaseModel):
    source: str = ""
    destination: str = ""
    new_name: str = ""
    confirm: bool = False

class VideoRequest(BaseModel):
    input: str
    output: str
    captions: str | None = None

class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)

class UploadRequest(BaseModel):
    video: str
    title: str = Field(min_length=1, max_length=100)
    description: str = ""
    tags: list[str] = []

@app.get("/api/status")
def status(x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    return {"status": "online", "assistant": bool(OPENAI_API_KEY),
            "workspace": str(WORKSPACE), "video_engine": "FFmpeg"}

@app.post("/api/chat")
def api_chat(req: ChatRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return {"reply": chat(req.message)}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/api/memory")
def memory(x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    return {"messages": recent_messages(30)}

@app.delete("/api/memory")
def delete_memory(x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    clear_memory()
    return {"ok": True}

@app.post("/api/action/open-app")
def api_open_app(req: AppRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return open_app(req.app)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.get("/api/files")
def api_files(path: str = ".", x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return {"items": list_workspace(path)}
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/files/folder")
def api_folder(req: FolderRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return create_folder(req.path)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/pc/rename")
def api_rename(req: FileOperationRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return rename_item(req.source, req.new_name, req.confirm)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/pc/copy")
def api_copy(req: FileOperationRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return copy_item(req.source, req.destination, req.confirm)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/pc/move")
def api_move(req: FileOperationRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return move_item(req.source, req.destination, req.confirm)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/pc/delete")
def api_delete(req: FileOperationRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return delete_item(req.source, req.confirm)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/research")
def api_research(req: SearchRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return {"results": search_web(req.query)}
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/api/video/short")
def api_short(req: VideoRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        return render_short(req.input, req.output, req.captions)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/youtube/upload-private")
def api_upload(req: UploadRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    try:
        # Explicit endpoint name and private visibility prevent accidental public publishing.
        return upload_private(req.video, req.title, req.description, req.tags)
    except Exception as e:
        raise HTTPException(400, str(e))

@app.post("/api/vision")
async def api_vision(file: UploadFile = File(...),
                     x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    if not OPENAI_API_KEY:
        raise HTTPException(503, "Configure GROQ_API_KEY in .env to enable vision.")
    if not GROQ_VISION_MODEL:
        raise HTTPException(503, "Configure GROQ_VISION_MODEL in .env to enable vision.")
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(415, "Upload a valid image file.")
    data = await file.read()
    if not data:
        raise HTTPException(400, "The uploaded image is empty.")
    if len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "Image must be 8 MB or smaller.")
    mime = file.content_type
    encoded = base64.b64encode(data).decode("ascii")
    client = OpenAI(api_key=OPENAI_API_KEY, base_url="https://api.groq.com/openai/v1")
    try:
        response = client.chat.completions.create(
            model=GROQ_VISION_MODEL,
            messages=[{"role": "user", "content": [
                {"type": "text", "text": "Describe this image and answer what is visibly present. Do not infer sensitive traits."},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}}
            ]}],
            max_completion_tokens=1024
        )
        analysis = response.choices[0].message.content or "I could not analyze this image."
        return {"analysis": analysis}
    except Exception as exc:
        raise HTTPException(502, f"Vision provider error: {exc}")

@app.post("/api/speak")
async def api_speak(req: ChatRequest, x_ultron_token: str | None = Header(default=None)):
    authorize(x_ultron_token)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
        path = Path(f.name)
    try:
        communicate = edge_tts.Communicate(req.message, EDGE_TTS_VOICE)
        await communicate.save(str(path))
        return FileResponse(path, media_type="audio/mpeg",
                            filename="ultron_voice.mp3",
                            background=None)
    except Exception as e:
        path.unlink(missing_ok=True)
        raise HTTPException(500, str(e))
