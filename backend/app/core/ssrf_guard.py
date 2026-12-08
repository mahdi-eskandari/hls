"""جلوگیری از SSRF: آدرس‌های داخلی بعد از resolve شدن DNS مسدود می‌شوند."""
import ipaddress
import socket
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"http", "https"}


class UnsafeURLError(ValueError):
    pass


def _is_forbidden(ip: ipaddress._BaseAddress) -> bool:
    return (
        not ip.is_global      # شامل شبکه‌های خصوصی و CGNAT
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local      # شامل 169.254.x.x (متادیتای ابری)
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def validate_url(raw: str) -> str:
    url = (raw or "").strip()
    if len(url) > 2048:
        raise UnsafeURLError("لینک خیلی طولانی است.")
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        raise UnsafeURLError("لینک نامعتبر است.")
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeURLError("فقط لینک‌های http و https مجاز هستند.")
    host = parsed.hostname
    if not host:
        raise UnsafeURLError("لینک نامعتبر است.")

    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise UnsafeURLError("آدرس سایت پیدا نشد.")

    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if _is_forbidden(ip):
            raise UnsafeURLError("این آدرس مجاز نیست.")
    return url
