"""Exchange session detection helpers.

This module attempts to detect reasonable session start/end times and timezone for a symbol.
It uses yfinance to read the ticker metadata when available and falls back to a small mapping.
"""
from typing import Optional, Tuple

import yfinance as yf

# Default session mapping for some known exchanges. These are conservative defaults and may
# not reflect special sessions, pre/post market or lunch breaks.
_EXCHANGE_SESSION_MAP = {
    "NYSE": ("America/New_York", "09:30", "16:00"),
    "NasdaqGS": ("America/New_York", "09:30", "16:00"),
    "Nasdaq": ("America/New_York", "09:30", "16:00"),
    "ARCA": ("America/New_York", "09:30", "16:00"),
    "LSE": ("Europe/London", "08:00", "16:30"),
    "JPX": ("Asia/Tokyo", "09:00", "15:00"),
    "TSE": ("Asia/Tokyo", "09:00", "15:00"),
    "ASX": ("Australia/Sydney", "10:00", "16:00"),
    # Crypto / 24/7
    "CRYPTO": ("UTC", "00:00", "23:59"),
}


def detect_exchange_session(symbol: str) -> Optional[Tuple[str, str, str]]:
    """Try to detect timezone and session hours for `symbol`.

    Returns (tzname, session_start, session_end) or None if not detected — callers should handle fallback.

    Approach:
    1. Ask yfinance.Ticker(symbol).info for 'exchange' and 'exchangeTimezoneName'.
    2. If exchange found, try to find mapping in _EXCHANGE_SESSION_MAP.
    3. If timezone exists but exchange not mapped, return the timezone with conservative hours 00:00-23:59 (safe fallback).
    """
    try:
        tk = yf.Ticker(symbol)
        info = tk.info or {}
    except Exception:
        info = {}

    exchange = info.get("exchange") or info.get("shortName")
    tz = info.get("exchangeTimezoneName") or info.get("timezone")

    # Try to map by exact exchange key
    if exchange and exchange in _EXCHANGE_SESSION_MAP:
        return _EXCHANGE_SESSION_MAP[exchange]

    # Try mapping by NSE/market keywords
    if exchange:
        for key, val in _EXCHANGE_SESSION_MAP.items():
            if key.lower() in exchange.lower():
                return val

    # If timezone is available we can return tz with a day-range fallback
    if tz:
        return (tz, "00:00", "23:59")

    return None
