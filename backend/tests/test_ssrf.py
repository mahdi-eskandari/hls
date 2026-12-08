import pytest

from app.core.ssrf_guard import UnsafeURLError, validate_url


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/x",
        "http://127.0.0.1/x",
        "http://10.0.0.5/x",
        "http://192.168.1.1/x",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/x",
        "ftp://example.com/x",
        "file:///etc/passwd",
        "not a url",
    ],
)
def test_blocked(url):
    with pytest.raises(UnsafeURLError):
        validate_url(url)


def test_public_ip_allowed():
    assert validate_url("https://93.184.216.34/video.m3u8").startswith("https://")
