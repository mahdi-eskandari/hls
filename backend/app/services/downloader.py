"""wrapper دور yt_dlp. هرگز از subprocess و رشته‌ی shell استفاده نمی‌کنیم."""
from typing import Any

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from app.core.config import settings

ALLOWED_HEADERS = {"referer", "user-agent", "cookie", "origin"}


class ExtractError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def clean_headers(headers: dict[str, str] | None) -> dict[str, str]:
    if not headers:
        return {}
    out = {}
    for k, v in headers.items():
        if k.lower() in ALLOWED_HEADERS and "\n" not in v and "\r" not in v:
            out[k] = v[:2000]
    return out


def classify_error(msg: str) -> ExtractError:
    low = msg.lower()
    if "drm" in low:
        return ExtractError("drm", "این ویدیو با DRM محافظت شده و قابل دانلود نیست.")
    if "private" in low:
        return ExtractError("private", "ویدیو خصوصی است.")
    if "confirm your age" in low or "age-restricted" in low or "age restricted" in low:
        return ExtractError("age_restricted", "این ویدیو محدودیت سنی دارد.")
    if "sign in to confirm" in low:
        return ExtractError("bot_check", "سایت مبدا درخواست را مسدود کرد. بعداً دوباره تلاش کن.")
    if "unsupported url" in low or "invalid url" in low:
        return ExtractError("invalid_url", "لینک نامعتبر یا پشتیبانی‌نشده است.")
    if "403" in low:
        return ExtractError("forbidden", "سایت دسترسی نداد (403). Referer یا Cookie را در تنظیمات پیشرفته وارد کن.")
    return ExtractError("unknown", "استخراج اطلاعات ویدیو ناموفق بود.")


def extract_info(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": settings.extract_timeout_seconds,
        "http_headers": clean_headers(headers),
    }
    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except DownloadError as e:
        raise classify_error(str(e))
    except Exception:
        raise ExtractError("unknown", "خطای غیرمنتظره در استخراج اطلاعات.")

    if not info:
        raise ExtractError("unknown", "اطلاعاتی پیدا نشد.")
    if info.get("_type") == "playlist":
        raise ExtractError("playlist", "پلی‌لیست در فازهای بعدی پشتیبانی می‌شود. لینک یک ویدیو بده.")
    return info


def to_response(info: dict[str, Any]) -> dict[str, Any]:
    formats = []
    for f in info.get("formats") or []:
        if f.get("ext") == "mhtml" or f.get("format_note") == "storyboard":
            continue
        has_v = f.get("vcodec") not in (None, "none")
        has_a = f.get("acodec") not in (None, "none")
        if not has_v and not has_a:
            # بعضی m3u8 ها codec نامشخص دارند؛ آن‌ها را ویدیو فرض می‌کنیم
            kind = "video+audio"
        else:
            kind = "video+audio" if has_v and has_a else ("video" if has_v else "audio")
        formats.append(
            {
                "format_id": str(f["format_id"]),
                "ext": f.get("ext"),
                "resolution": f.get("resolution"),
                "height": f.get("height"),
                "fps": f.get("fps"),
                "vcodec": f.get("vcodec"),
                "acodec": f.get("acodec"),
                "filesize": f.get("filesize") or f.get("filesize_approx"),
                "tbr": f.get("tbr"),
                "kind": kind,
            }
        )
    return {
        "title": info.get("title") or "بدون عنوان",
        "webpage_url": info.get("webpage_url") or info.get("original_url") or "",
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "uploader": info.get("uploader") or info.get("channel"),
        "platform": info.get("extractor_key"),
        "is_live": bool(info.get("is_live")),
        "formats": formats,
    }
