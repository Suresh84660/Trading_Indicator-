import importlib
import yfinance as yf
from indicator.exchanges import detect_exchange_session


def test_detect_exchange_session_by_exchange(monkeypatch):
    class FakeTicker:
        info = {"exchange": "NasdaqGS", "exchangeTimezoneName": "America/New_York"}

    monkeypatch.setattr(yf, "Ticker", lambda symbol: FakeTicker())
    res = detect_exchange_session("AAPL")
    assert res == ("America/New_York", "09:30", "16:00")


def test_detect_exchange_session_by_tz_only(monkeypatch):
    class FakeTicker:
        info = {"exchangeTimezoneName": "Europe/London"}

    monkeypatch.setattr(yf, "Ticker", lambda symbol: FakeTicker())
    res = detect_exchange_session("VOD.L")
    assert res == ("Europe/London", "00:00", "23:59")


def test_detect_exchange_session_none(monkeypatch):
    class FakeTicker:
        info = {}

    monkeypatch.setattr(yf, "Ticker", lambda symbol: FakeTicker())
    res = detect_exchange_session("UNKNOWN")
    assert res is None
