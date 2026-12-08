import asyncio
import json
import mimetypes
import shutil
import uuid
from pathlib import Path
from typing import Literal

import redis.asyncio as aioredis
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.ssrf_guard import UnsafeURLError, validate_url
from app.services import jobs as store
from app.services.downloader import clean_headers
from app.workers.tasks import download as download_task

router = APIRouter()
ACTIVE = {"queued", "downloading", "merging", "converting"}


class JobCreate(BaseModel):
    url: str
    mode: Literal["video", "audio"] = "video"
    max_height: int | None = Field(default=None, ge=1, le=8640)
    headers: dict[str, str] | None = None


@router.post("/jobs", status_code=201)
def create_job(req: JobCreate):
    try:
        url = validate_url(req.url)
    except UnsafeURLError as e:
        raise HTTPException(status_code=400, detail={"code": "unsafe_url", "message": str(e)})

    job_id = uuid.uuid4().hex
    store.create(
        job_id,
        {
            "id": job_id,
            "status": "queued",
            "progress": 0.0,
            "speed": None,
            "eta": None,
            "stream": 1,
            "error": None,
            "filename": None,
            "file_size": None,
            "file_path": None,
            "url": url,
        },
    )
    download_task.delay(job_id, url, req.mode, req.max_height, clean_headers(req.headers))
    return {"id": job_id}


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = store.load(job_id) if store.valid_id(job_id) else None
    if not job:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "کار پیدا نشد."})
    return store.public_view(job)


@router.delete("/jobs/{job_id}")
def delete_job(job_id: str):
    job = store.load(job_id) if store.valid_id(job_id) else None
    if not job:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "کار پیدا نشد."})
    if job["status"] in ACTIVE:
        store.request_cancel(job_id)
        if job["status"] == "queued":
            store.update(job_id, status="cancelled")
        return {"ok": True, "cancelling": True}
    shutil.rmtree(Path(settings.download_dir) / job_id, ignore_errors=True)
    store.delete(job_id)
    return {"ok": True}


@router.get("/files/{token}")
def get_file(token: str):
    job_id = store.verify_token(token)
    if not job_id:
        raise HTTPException(status_code=403, detail={"code": "bad_token", "message": "لینک نامعتبر یا منقضی شده است."})
    job = store.load(job_id)
    if not job or job.get("status") != "done" or not job.get("file_path"):
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "فایل پیدا نشد."})

    path = Path(job["file_path"]).resolve()
    root = Path(settings.download_dir).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "فایل پیدا نشد."})

    media = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(path, filename=job["filename"], media_type=media)


@router.websocket("/ws/jobs/{job_id}")
async def ws_job(ws: WebSocket, job_id: str):
    await ws.accept()
    ar = aioredis.from_url(settings.redis_url, decode_responses=True)
    try:
        last = None
        while True:
            raw = await ar.get(f"job:{job_id}") if store.valid_id(job_id) else None
            if raw is None:
                await ws.send_json({"id": job_id, "status": "not_found"})
                break
            view = store.public_view(json.loads(raw))
            if view != last:
                await ws.send_json(view)
                last = view
            if view["status"] in store.TERMINAL:
                break
            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        pass
    finally:
        await ar.aclose()
        try:
            await ws.close()
        except RuntimeError:
            pass
