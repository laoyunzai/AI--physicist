import asyncio
import re
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from ai_scientist.web_runner import discover_artifacts
from web.backend.runner_adapter import run_observable_pipeline
from web.backend.models import FeedbackCreate, RunCreate, SessionKeys
from web.backend.run_manager import RunManager
from web.backend.session_keys import SessionKeyStore
from ai_scientist.skills import SkillRegistry, _parse_frontmatter, skill_to_dict

skill_registry = SkillRegistry(Path(__file__).parent.parent.parent / "skills")

app = FastAPI(title="AI-Physicist Web Console")
manager = RunManager()
session_keys = SessionKeyStore()
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/models")
def models():
    return {
        "providers": [
            {"id": "openai", "models": ["gpt-4o-2024-05-13", "gpt-4o-mini-2024-07-18"]},
            {"id": "anthropic", "models": ["claude-3-5-sonnet-20240620"]},
            {"id": "deepseek", "models": ["deepseek-chat", "deepseek-reasoner", "deepseek-v4-pro"]},
            {"id": "openrouter", "models": ["llama3.1-405b"]},
            {"id": "gemini", "models": ["gemini-1.5-pro", "gemini-1.5-flash"]},
        ],
        "key_status": session_keys.redacted_status(),
    }


@app.post("/api/settings/session-keys")
def set_session_keys(payload: SessionKeys):
    session_keys.set_keys(payload.keys)
    return {"key_status": session_keys.redacted_status()}


@app.post("/api/runs")
async def create_run(payload: RunCreate):
    if not session_keys.has_key(payload.model_provider):
        raise HTTPException(status_code=400, detail=f"Missing API key for provider {payload.model_provider}")
    try:
        run = manager.create_run(payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail={"active_run_id": str(exc)}) from exc
    asyncio.create_task(run_observable_pipeline(manager, run.id, session_keys))
    return run


@app.get("/api/runs")
def list_runs():
    return manager.list_runs()


@app.get("/api/runs/history")
def list_run_history():
    return manager.list_history()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return manager.get_run(run_id)


@app.delete("/api/runs/{run_id}")
def delete_run(run_id: str):
    try:
        manager.delete_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"deleted": run_id}


@app.post("/api/runs/{run_id}/feedback")
def add_feedback(run_id: str, payload: FeedbackCreate):
    return manager.add_feedback(run_id, payload)


@app.post("/api/runs/{run_id}/pause")
def pause(run_id: str):
    return manager.request_pause(run_id)


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: str):
    return manager.request_resume(run_id)


@app.post("/api/runs/{run_id}/cancel")
def cancel(run_id: str):
    return manager.request_cancel(run_id)


@app.get("/api/runs/{run_id}/events")
def events(run_id: str):
    return manager.list_events(run_id)


@app.get("/api/runs/{run_id}/artifacts")
def artifacts(run_id: str):
    run = manager.get_run(run_id)
    return discover_artifacts(Path(run.artifact_dir))


@app.get("/api/files")
def files(path: str):
    requested = Path(path)
    if not requested.is_absolute():
        requested = PROJECT_ROOT / requested
    resolved = requested.resolve()
    try:
        resolved.relative_to(PROJECT_ROOT)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="File is outside the project") from exc
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(resolved)


@app.websocket("/api/runs/{run_id}/stream")
async def stream(websocket: WebSocket, run_id: str):
    await websocket.accept()
    queue = manager.subscribe(run_id)
    try:
        for event in manager.events.get(run_id, []):
            await websocket.send_json(event.model_dump())
        while True:
            event = await queue.get()
            await websocket.send_json(event.model_dump())
    except WebSocketDisconnect:
        manager.unsubscribe(run_id, queue)


@app.get("/api/skills")
def list_skills():
    return [skill_to_dict(skill) for skill in skill_registry.list_skills()]


@app.post("/api/skills/upload")
async def upload_skill(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
        meta, _body = _parse_frontmatter(text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Uploaded skill must be a UTF-8 SKILL.md with valid frontmatter") from exc

    name = str(meta.get("name", "")).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,80}", name):
        raise HTTPException(status_code=400, detail="Skill name must use lowercase letters, numbers, hyphens, or underscores")

    skill_dir = skill_registry.root / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    path = skill_dir / "SKILL.md"
    path.write_text(text, encoding="utf-8")
    return skill_to_dict(skill_registry.get_skill(name), include_body=True)


@app.get("/api/skills/{skill_name}")
def get_skill(skill_name: str):
    try:
        return skill_to_dict(skill_registry.get_skill(skill_name), include_body=True)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Skill not found: {skill_name}") from exc
