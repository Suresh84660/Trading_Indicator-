"""Send a sample alert JSON to the local webhook receiver.

Usage:
    python scripts/send_alert.py
"""
import json
from pathlib import Path
import requests

ALERT_PATH = Path(__file__).parents[1] / "examples" / "alert_example.json"
WEBHOOK_URL = "http://127.0.0.1:5000/webhook"


def main():
    payload = json.loads(ALERT_PATH.read_text())
    print(f"Sending alert to {WEBHOOK_URL}:\n{json.dumps(payload, indent=2)}")
    r = requests.post(WEBHOOK_URL, json=payload)
    print("Response:", r.status_code, r.text)


if __name__ == "__main__":
    main()
