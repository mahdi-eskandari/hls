import shutil
import time
from pathlib import Path

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadCancelled, DownloadError

from app.core.config import settings
from app.services import jobs as store
from app.services.downloader import classify_error, clean_headers
from app.workers.celery_app import celery_app

# MAX_FILESIZE = 500 * 1024 * 1024  # سقف مهمان: 500MB
MAX_FILESIZE = 2 * 1024 * 1024 * 1024  # 2GB
FILE_TTL = 2 * 3600
SKIP_SUFFIXES = (".part", ".ytdl", ".temp", ".tmp")


def _find_output(outdir: Path) -> Path | None:
    files = [p for p in outdir.iterdir() if p.is_file() and not p.name.endswith(SKIP_SUFFIXES)]
    return max(files, key=lambda p: p.stat().st_size) if files else None


def _build_opts(job_id, outdir, mode, max_height, headers, hook, pp_hook) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": str(outdir / "%(title).80s.%(ext)s"),
        "windowsfilenames": True,
        "http_headers": clean_headers(headers),
        "concurrent_fragment_downloads": 8,
        "max_filesize": MAX_FILESIZE,
        "socket_timeout": 30,
        "retries": 5,
        "fragment_retries": 10,
        "progress_hooks": [hook],
        "postprocessor_hooks": [pp_hook],
    }
    if mode == "audio":
        opts["format"] = "ba/b"
        opts["postprocessors"] = [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
        ]
    else:
        h = f"[height<={max_height}]" if max_height else ""
        opts["format"] = f"bv*{h}[ext=mp4]+ba[ext=m4a]/bv*{h}+ba/b{h}/b"
        opts["merge_output_format"] = "mp4"
    return opts


@celery_app.task(name="app.workers.tasks.download")
def download(job_id: str, url: str, mode: str, max_height: int | None, headers: dict | None):
    outdir = Path(settings.download_dir) / job_id
    outdir.mkdir(parents=True, exist_ok=True)

    if store.is_cancelled(job_id):
        store.update(job_id, status="cancelled")
        shutil.rmtree(outdir, ignore_errors=True)
        return

    store.update(job_id, status="downloading")
    state = {"finished": 0, "last": 0.0, "bytes": 0, "too_big": False, "live": False}

    def reject_live(info, *, incomplete=False):
        if info.get("is_live"):
            state["live"] = True
            return "live stream"
        return None

    def hook(d):
        if store.is_cancelled(job_id):
            raise DownloadCancelled()
        # max_filesize روی HLS اثر ندارد، پس حجم را خودمان کنترل می‌کنیم
        if state["bytes"] + (d.get("downloaded_bytes") or 0) > MAX_FILESIZE:
            state["too_big"] = True
            raise DownloadCancelled()
        if d["status"] == "downloading":
            now = time.time()
            if now - state["last"] < 0.4:
                return
            state["last"] = now
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            if total:
                pct = done / total * 100
            elif d.get("fragment_count"):
                pct = (d.get("fragment_index") or 0) / d["fragment_count"] * 100
            else:
                pct = 0
            store.update(
                job_id,
                status="downloading",
                progress=round(min(pct, 100), 1),
                speed=d.get("speed"),
                eta=d.get("eta"),
                stream=state["finished"] + 1,
            )
        elif d["status"] == "finished":
            state["finished"] += 1
            state["bytes"] += d.get("downloaded_bytes") or d.get("total_bytes") or 0

    def pp_hook(d):
        if d["status"] != "started":
            return
        name = d.get("postprocessor") or ""
        if "Merger" in name:
            store.update(job_id, status="merging", progress=100, speed=None, eta=None)
        elif "ExtractAudio" in name or "Convertor" in name or "Remuxer" in name:
            store.update(job_id, status="converting", progress=100, speed=None, eta=None)

    opts = _build_opts(job_id, outdir, mode, max_height, headers, hook, pp_hook)
    opts["match_filter"] = reject_live

    try:
        with YoutubeDL(opts) as ydl:
            ydl.download([url])
    except DownloadCancelled:
        shutil.rmtree(outdir, ignore_errors=True)
        if state["too_big"]:
            store.update(job_id, status="failed", error="حجم فایل بیشتر از 500 مگابایت است.")
        else:
            store.update(job_id, status="cancelled")
        return
    except DownloadError as e:
        err = classify_error(str(e))
        msg = "دانلود ناموفق بود." if err.code == "unknown" else err.message
        shutil.rmtree(outdir, ignore_errors=True)
        store.update(job_id, status="failed", error=msg)
        return
    except Exception:
        shutil.rmtree(outdir, ignore_errors=True)
        store.update(job_id, status="failed", error="خطای غیرمنتظره در دانلود.")
        return

    if state["live"]:
        shutil.rmtree(outdir, ignore_errors=True)
        store.update(job_id, status="failed", error="دانلود پخش زنده پشتیبانی نمی‌شود.")
        return

    out = _find_output(outdir)
    if out is None:
        shutil.rmtree(outdir, ignore_errors=True)
        store.update(
            job_id,
            status="failed",
            error="فایلی ساخته نشد. شاید حجم فایل از 500 مگابایت بیشتر است.",
        )
        return

    store.update(
        job_id,
        status="done",
        progress=100,
        speed=None,
        eta=None,
        filename=out.name,
        file_size=out.stat().st_size,
        file_path=str(out),
    )


@celery_app.task(name="app.workers.tasks.cleanup_expired")
def cleanup_expired():
    root = Path(settings.download_dir)
    if not root.exists():
        return
    now = time.time()
    for d in root.iterdir():
        if d.is_dir() and now - d.stat().st_mtime > FILE_TTL:
            shutil.rmtree(d, ignore_errors=True)
