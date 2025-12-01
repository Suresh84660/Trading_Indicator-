"""Simple SQLite storage for webhook alerts."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

DB_PATH = Path(__file__).parent / "alerts.db"


def init_db(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or DB_PATH
    conn = sqlite3.connect(str(path))
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            received_at TEXT NOT NULL,
            signature TEXT,
            payload TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def store_alert(payload: Dict[str, Any], signature: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> int:
    """Insert an alert JSON into the alerts table.

    Returns the inserted row ID.
    """
    own_conn = conn is None
    if conn is None:
        conn = init_db()

    cursor = conn.cursor()
    # Use timezone-aware UTC datetime to avoid deprecation of utcnow()
    # Normalize ISO to use a 'Z' suffix for UTC (e.g. 2025-12-01T12:00:00Z)
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    cursor.execute("INSERT INTO alerts (received_at, signature, payload) VALUES (?, ?, ?)", (now, signature, json.dumps(payload)))
    conn.commit()
    rowid = cursor.lastrowid

    if own_conn:
        conn.close()

    return rowid


def fetch_alerts(limit: int = 100, conn: Optional[sqlite3.Connection] = None):
    own_conn = conn is None
    if conn is None:
        conn = init_db()

    cursor = conn.cursor()
    cursor.execute("SELECT id, received_at, signature, payload FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()

    if own_conn:
        conn.close()

    return [
        {
            "id": r[0],
            "received_at": r[1],
            "signature": r[2],
            "payload": json.loads(r[3]) if r[3] else None,
        }
        for r in rows
    ]
