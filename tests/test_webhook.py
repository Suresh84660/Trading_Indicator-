import hmac
import hashlib
import importlib
import os
import json

from pathlib import Path


def make_signature(secret: str, payload_bytes: bytes) -> str:
    return hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()


def test_webhook_rejects_bad_signature(monkeypatch, tmp_path):
    # set secret and reload server module so it picks up the env var
    monkeypatch.setenv("WEBHOOK_SECRET", "test-secret")
    import webhook.server as server
    importlib.reload(server)

    app = server.app
    client = app.test_client()

    payload = {"hello": "world"}
    raw = json.dumps(payload).encode("utf-8")
    bad_sig = "deadbeef"

    resp = client.post("/webhook", data=raw, headers={"Content-Type": "application/json", "X-Signature": bad_sig})
    assert resp.status_code == 401


def test_webhook_accepts_signature_and_stores(monkeypatch, tmp_path):
    # Set secret and ensure storage DB path points to a temp file
    monkeypatch.setenv("WEBHOOK_SECRET", "another-secret")
    # point DB to tmp file to avoid polluting repo
    from webhook import storage

    tmpdb = tmp_path / "alerts_test.db"
    monkeypatch.setattr(storage, "DB_PATH", tmpdb)

    import webhook.server as server
    importlib.reload(server)

    app = server.app
    client = app.test_client()

    payload = {"symbol": "TEST", "price": 123.4}
    raw = json.dumps(payload).encode("utf-8")
    sig = make_signature("another-secret", raw)

    resp = client.post("/webhook", data=raw, headers={"Content-Type": "application/json", "X-Signature": sig})
    assert resp.status_code == 200
    js = resp.get_json()
    assert "id" in js

    # DB should contain the row
    rows = storage.fetch_alerts(limit=10)
    assert len(rows) == 1
    assert rows[0]["payload"]["symbol"] == "TEST"


def test_webhook_accepts_sig_query_param(monkeypatch, tmp_path):
    # Some webhook senders (like TradingView) can't set custom headers — allow query param
    monkeypatch.setenv("WEBHOOK_SECRET", "qsecret")
    from webhook import storage
    tmpdb = tmp_path / "alerts_q.db"
    monkeypatch.setattr(storage, "DB_PATH", tmpdb)

    import webhook.server as server
    importlib.reload(server)

    app = server.app
    client = app.test_client()

    payload = {"symbol": "Q"}
    raw = json.dumps(payload).encode("utf-8")
    sig = make_signature("qsecret", raw)

    # send signature via query param `sig`
    resp = client.post(f"/webhook?sig={sig}", data=raw, headers={"Content-Type": "application/json"})
    assert resp.status_code == 200
    rows = storage.fetch_alerts(limit=5)
    assert rows and rows[0]["payload"]["symbol"] == "Q"
