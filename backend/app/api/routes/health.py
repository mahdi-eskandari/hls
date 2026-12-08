from fastapi import APIRouter
from yt_dlp.version import __version__ as ytdlp_version

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok", "yt_dlp": ytdlp_version}
