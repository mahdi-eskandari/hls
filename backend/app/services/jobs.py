"""ذخیره‌ی وضعیت Jobها در Redis + توکن امضاشده برای لینک دانلود."""
import hashlib
import hmac
import json
import re
import time

import redis

from app.core.config import settings

TERMINAL = {"done", "failed", "cancelled", "not_found"}
JOB_TTL = 2 * 3600  # وضعیت و لینک دانلود 2 ساعت اعتبار دارند

_r = redis.Redis.from_url(settings.redis_url, decode_responses=True)


def valid_id(job_id: str) -> bool:
    return bool(re.fullmatch(r"[0-9a-f]{32}", job_id or ""))


def _key(job_id: str) -> str:
    return f"job:{job_id}"


def create(job_id: str, data: dict) -> None:
    _r.set(_key(job_id), json.dumps(data), ex=JOB_TTL)


def load(job_id: str) -> dict | None:
    raw = _r.get(_key(job_id))
    return json.loads(raw) if raw else None


def update(job_id: str, **fields) -> None:
    job = load(job_id)
    if job is None:
        return
    job.update(fields)
    _r.set(_key(job_id), json.dumps(job), ex=JOB_TTL)


def delete(job_id: str) -> None:
    _r.delete(_key(job_id), f"{_key(job_id)}:cancel")


def request_cancel(job_id: str) -> None:
    _r.set(f"{_key(job_id)}:cancel", "1", ex=JOB_TTL)


def is_cancelled(job_id: str) -> bool:
    return _r.exists(f"{_key(job_id)}:cancel") == 1


def _sign(msg: str) -> str:
    return hmac.new(settings.secret_key.encode(), msg.encode(), hashlib.sha256).hexdigest()[:32]


def make_token(job_id: str, ttl: int = JOB_TTL) -> str:
    exp = int(time.time()) + ttl
    payload = f"{job_id}.{exp}"
    return f"{payload}.{_sign(payload)}"


def verify_token(token: str) -> str | None:
    try:
        job_id, exp, sig = token.split(".")
    except ValueError:
        return None
    if not valid_id(job_id) or not exp.isdigit() or int(exp) < time.time():
        return None
    if not hmac.compare_digest(sig, _sign(f"{job_id}.{exp}")):
        return None
    return job_id


def public_view(job: dict) -> dict:
    keys = ("id", "status", "progress", "speed", "eta", "stream", "error", "filename", "file_size")
    view = {k: job.get(k) for k in keys}
    view["download_url"] = (
        f"/api/files/{make_token(job['id'])}" if job.get("status") == "done" else None
    )
    return view
