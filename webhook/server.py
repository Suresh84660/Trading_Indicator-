"""Webhook receiver with optional HMAC verification and persistence.

Security: Set the `WEBHOOK_SECRET` environment variable or create a `.env` file with
`WEBHOOK_SECRET=<your-secret-here>` to enable HMAC-SHA256 signature checking. TradingView doesn't
sign payloads automatically, so you will need to configure your alert sender to compute HMAC
with the same secret and include it as the `X-Signature` header (hex-encoded).

This server also persists received payloads to `webhook/alerts.db`.
"""
import hashlib
import hmac
import json
import os
from typing import Optional

from flask import Flask, request, jsonify

from .storage import init_db, store_alert

# Try loading .env for local dev if present
try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    # python-dotenv not installed / not needed
    pass

app = Flask(__name__)

# Shared secret — optional. If set, webhook will require `X-Signature` on POST
WEBHOOK_SECRET: Optional[str] = os.environ.get("WEBHOOK_SECRET")


def _verify_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """Verify incoming request raw body against signature header using HMAC-SHA256.

    The header should be a hex-encoded digest of HMAC-SHA256(raw_body, WEBHOOK_SECRET).
    """
    if not WEBHOOK_SECRET:
        # no secret configured — accept all
        return True
    if not signature_header:
        return False

    try:
        # signature provided as hex string
        expected = hmac.new(WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature_header)
    except Exception:
        return False


@app.route("/webhook", methods=["POST"])
def webhook():
    raw = request.get_data() or b""
    # Accept signature either as header `X-Signature` or as URL query param `sig`.
    sig = request.headers.get("X-Signature") or request.args.get("sig")

    if not _verify_signature(raw, sig):
        return jsonify({"status": "error", "reason": "invalid signature"}), 401

    try:
        payload = request.json or {}
    except Exception:
        # not valid JSON
        return jsonify({"status": "error", "reason": "invalid json"}), 400

    # Persist the alert into SQLite
    try:
        init_db()
        rowid = store_alert(payload, signature=sig)
    except Exception as e:  # pragma: no cover - robust logging
        app.logger.exception("Failed to store alert: %s", e)
        # still return ok so sender doesn't retry too often
        return jsonify({"status": "error", "reason": "storage failed"}), 500

    app.logger.info("Received webhook (id=%s): %s", rowid, json.dumps(payload))
    return jsonify({"status": "ok", "id": rowid}), 200


if __name__ == "__main__":
    app.run(port=5000, debug=True)
