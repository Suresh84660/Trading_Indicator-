import pandas as pd

from indicator import compute_rsi, compute_ema, compute_signals


def make_series(values):
    return pd.Series(values)


def test_rsi_length_and_range():
    s = make_series([1, 2, 3, 2, 3, 2, 3, 4, 3, 2, 1, 2, 3, 4, 5])
    rsi = compute_rsi(s, period=5)
    assert len(rsi) == len(s)
    assert rsi.max() <= 100
    assert rsi.min() >= 0


def test_ema_simple():
    s = make_series([1, 2, 3, 4, 5])
    ema = compute_ema(s, period=3)
    assert ema.iloc[-1] > 0


def test_signals_columns_and_values():
    df = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=10),
        "close": [1,2,3,4,5,6,7,8,9,10]
    })
    out = compute_signals(df, close_col="close", rsi_period=2, ema_period=3)
    assert "rsi" in out.columns
    assert "ema" in out.columns
    assert "signal" in out.columns
