from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_extract_blocks_localhost():
    r = client.post("/api/extract", json={"url": "http://127.0.0.1:8000/x.m3u8"})
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "unsafe_url"
