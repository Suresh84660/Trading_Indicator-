"""Indicator algorithms: RSI + EMA signal implementation"""
from typing import Optional

import numpy as np
import pandas as pd


def compute_ema(series: pd.Series, period: int) -> pd.Series:
    """Compute exponential moving average (EMA) for a pandas Series.

    Args:
        series: price series (close prices)
        period: lookback period

    Returns:
        pd.Series with the EMA values.
    """
    return series.ewm(span=period, adjust=False).mean()


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Compute the Wilder RSI for a pandas Series.

    This implementation follows the common exponentially smoothed RSI (Wilder) method.
    """
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    # Use Wilder's smoothing: first average is simple mean, following values use EMA-like smoothing
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()

    # Fill first values with rolling means then use the ema-like smoothing
    avg_gain = avg_gain.combine_first(gain.ewm(alpha=1 / period, adjust=False).mean())
    avg_loss = avg_loss.combine_first(loss.ewm(alpha=1 / period, adjust=False).mean())

    rs = avg_gain / (avg_loss.replace(0, np.nan))
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.fillna(0)
    return rsi


def compute_signals(df: pd.DataFrame,
                    close_col: str = "close",
                    rsi_period: int = 14,
                    ema_period: int = 50,
                    rsi_oversold: int = 30,
                    rsi_overbought: int = 70) -> pd.DataFrame:
    """Compute combined indicator signals on OHLCV DataFrame.

    Signals logic (example):
    - Long signal when RSI crosses above oversold and close > EMA
    - Short signal when RSI crosses below overbought and close < EMA

    Returns a copy of the DataFrame with new columns: `rsi`, `ema`, `signal`.
    """
    df = df.copy()
    close = df[close_col]

    df["rsi"] = compute_rsi(close, rsi_period)
    df["ema"] = compute_ema(close, ema_period)

    # Detect RSI crossovers (use shift)
    rsi = df["rsi"]
    prev_rsi = rsi.shift(1)

    long = (prev_rsi <= rsi_oversold) & (rsi > rsi_oversold) & (close > df["ema"])
    short = (prev_rsi >= rsi_overbought) & (rsi < rsi_overbought) & (close < df["ema"])

    df["signal"] = ""
    df.loc[long, "signal"] = "long"
    df.loc[short, "signal"] = "short"

    return df


if __name__ == "__main__":
    # quick smoke test
    prices = pd.Series([1, 2, 3, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    print(compute_rsi(prices))
