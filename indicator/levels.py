"""Compute session levels and generate a Pine v5 snippet.

This module provides utilities to compute yesterday and today session levels
and to generate a Pine v5 script that can plot these levels on TradingView.

Assumptions (default behaviour):
- The input DataFrame is daily (or has a daily timeframe) with at least a `date` and `close`, `high`, `low`.
- For each `date` the module computes: yesterday_high, yesterday_low, yesterday_close, today_high_so_far, today_low_so_far.
- `today_high_so_far` and `today_low_so_far` are computed as the high/low for the current day up to the current row (works with intraday if input includes intraday rows keyed to same date).

The generator will produce a Pine v5 function that plots horizontal lines beginning at a date's start and continuing forward.
"""
from __future__ import annotations

import dataclasses
from typing import Dict, Optional

import pandas as pd


@dataclasses.dataclass
class SessionLevels:
    date: pd.Timestamp
    yesterday_high: float
    yesterday_low: float
    yesterday_close: float
    today_high: Optional[float] = None
    today_low: Optional[float] = None


def compute_session_levels(df: pd.DataFrame, date_col: str = "date", tz: Optional[str] = None, session_start: str = "09:30", session_end: str = "16:00", keep_session_col: bool = False) -> pd.DataFrame:
    """Given an OHLC DataFrame with a date column, return a DataFrame augmented with levels.

    Args:
        df: DataFrame with columns: date (datetime-like), high, low, close
        date_col: name of the date column

    Returns:
        A copy of the DataFrame with columns added:
        - yesterday_high, yesterday_low, yesterday_close
        - today_high_so_far, today_low_so_far

    Notes:
        This function groups rows by date (day) to compute yesterday's full-day high/low/close. If the
        DataFrame is already daily (one row per day), today_high_so_far and today_low_so_far will be equal to high/low.
    """
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col])
    # If a timezone is provided, localize or convert timestamps so session boundaries are correct
    if tz:
        # If tz-naive -> treat timestamps as in tz (localize). If tz-aware, convert to tz.
        if df[date_col].dt.tz is None:
            df[date_col] = df[date_col].dt.tz_localize(tz)
        else:
            df[date_col] = df[date_col].dt.tz_convert(tz)

    # Create a session-day grouping used for session-level calculations. The session belongs to the
    # calendar day of its session start time. For intraday rows that occur before session_start time
    # (e.g., overnight bars), we map them to the previous session date.
    hh, mm = map(int, session_start.split(":"))
    eh, em = map(int, session_end.split(":"))

    def session_date(ts: pd.Timestamp) -> pd.Timestamp:
        # ts may be tz-aware
        ts_local = ts
        if hasattr(ts, "tzinfo") and ts.tzinfo is not None:
            # make sure we operate in the provided timezone (already localized above)
            ts_local = ts
        # Compare time-of-day
        if ts_local.time() >= pd.Timestamp(f"{hh:02d}:{mm:02d}").time():
            return ts_local.normalize()
        else:
            return (ts_local - pd.Timedelta(days=1)).normalize()

    df["_session_day"] = df[date_col].apply(session_date)

    # Compute daily aggregates (full-day) to get yesterday's levels
    # For day-level aggregates we prefer values captured within the official session window
    def agg_day(group: pd.DataFrame) -> pd.Series:
        times = group[date_col].dt.time
        in_session = group[(times >= pd.Timestamp(f"{hh:02d}:{mm:02d}").time()) & (times <= pd.Timestamp(f"{eh:02d}:{em:02d}").time())]
        if not in_session.empty:
            day_high = in_session["high"].max()
            day_low = in_session["low"].min()
            day_close = in_session["close"].iloc[-1]
            # opening price for the session is the first open inside session window (if present)
            day_open = in_session["open"].iloc[0] if "open" in in_session.columns else float("nan")
        else:
            # fallback to full group
            day_high = group["high"].max()
            day_low = group["low"].min()
            day_close = group["close"].iloc[-1]
            day_open = group["open"].iloc[0] if "open" in group.columns else float("nan")
        return pd.Series({"day_high": day_high, "day_low": day_low, "day_close": day_close, "day_open": day_open})

    # Select only the columns used by agg_day so the groupby.apply doesn't operate on the
    # grouping column itself (avoids a FutureWarning about grouping columns being included).
    cols_needed = [date_col, "high", "low", "close"] + (["open"] if "open" in df.columns else [])
    daily = df.groupby("_session_day")[cols_needed].apply(agg_day)

    # Shift daily levels by 1 to get yesterday's levels
    daily["yesterday_high"] = daily["day_high"].shift(1)
    daily["yesterday_low"] = daily["day_low"].shift(1)
    daily["yesterday_close"] = daily["day_close"].shift(1)
    # add yesterday_open shifted from day_open
    if "day_open" in daily.columns:
        daily["yesterday_open"] = daily["day_open"].shift(1)
    else:
        daily["yesterday_open"] = pd.Series([float("nan")] * len(daily), index=daily.index)

    # Join these yesterday values back to the full-resolution DataFrame
    df = df.join(daily[["yesterday_high", "yesterday_low", "yesterday_close", "yesterday_open"]], on="_session_day")

    # For the "today" high/low so far, compute cummax / cummin within the session_day
    df["today_high_so_far"] = df.groupby("_session_day")["high"].cummax()
    df["today_low_so_far"] = df.groupby("_session_day")["low"].cummin()
    # session open for the day: first 'open' inside the session
    if "open" in df.columns:
        df["today_open"] = df.groupby("_session_day")["open"].transform("first")
    else:
        df["today_open"] = float("nan")

    if not keep_session_col:
        df = df.drop(columns=["_session_day"])  # don't leak internal col
    return df


def generate_pine_levels(levels: Dict[str, float], output_name: str = "generated_levels") -> str:
    """Generate a Pine v5 script snippet that declares and plots horizontal levels.

    Args:
        levels: mapping of label -> price. Prices should be numbers.
        output_name: script title/indicator name in the generated Pine script

    Returns:
        Multi-line Pine v5 code string. You can copy & paste this into TradingView's Pine editor.
    """
    # Escaping and basic formatting
    def fmt_label(k: str) -> str:
        return k.replace(" ", "_").lower()

    # We generate Pine v5 code that:
    # - Declares constants for each level
    # - On the last (most recent) bar in the dataset/chart, creates a horizontal line using line.new
    #   starting at this bar and extended to the right — this implements "start from present working day onwards".
    # - Adds alertcondition hooks for price crossing each level (both crossOver and crossUnder)

    header = [
        "// Generated by indicator Python generator",
        "//@version=5",
        f"indicator('{output_name}', overlay=true)",
        "src = close",
        "",
    ]

    body = []
    # Track the day's start index inside the generated Pine script so plotted lines start at the day's first bar
    body.append("var int __day_start_index = na")
    body.append("is_new_day = ta.change(time('D')) != 0")
    body.append("if is_new_day\n    __day_start_index := bar_index")
    body.append("")

    for label, price in levels.items():
        if price is None:
            continue
        var_name = fmt_label(label)
        # Use a constant for the level value
        body.append(f"{var_name} = {float(price)}")
        # var to hold a line handle and create it on the last bar, starting at today's first bar index
        body.append(f"var line {var_name}_line = na")
        body.append(
            f"if barstate.islast and na({var_name}_line) and not na(__day_start_index)\n    {var_name}_line := line.new(__day_start_index, {var_name}, bar_index + 1, {var_name}, xloc=xloc.bar_index, extend=extend.right, color=color.new(color.blue, 0), width=2)"
        )
        # label to show the value on the right side of the chart
        body.append(
            f"if barstate.islast and not na(__day_start_index)\n    label.new(bar_index, {var_name}, text=\"{label}: \" + str.tostring({var_name}), xloc=xloc.bar_index, yloc=yloc.price, style=label.style_label_right, color=color.blue, textcolor=color.white)"
        )

        # Add alert conditions for crossing
        body.append(
            f"cross_up_{var_name} = ta.crossover(close, {var_name})\ncross_down_{var_name} = ta.crossunder(close, {var_name})\nalertcondition(cross_up_{var_name}, title=\"Crossed above {label}\", message=\"Price crossed above {label}={price}\")\nalertcondition(cross_down_{var_name}, title=\"Crossed below {label}\", message=\"Price crossed below {label}={price}\")"
        )
        body.append("")

    return "\n".join(header + body)


if __name__ == "__main__":
    # Quick example of usage
    import io

    csv = io.StringIO("date,high,low,close\n2024-01-01,100,90,95\n2024-01-02,105,92,100\n2024-01-03,110,98,108\n")
    df = pd.read_csv(csv, parse_dates=["date"])
    out = compute_session_levels(df)
    print(out)
    sample_levels = {
        "yesterday_high": out.loc[2, "yesterday_high"],
        "yesterday_low": out.loc[2, "yesterday_low"],
        "yesterday_close": out.loc[2, "yesterday_close"],
        "today_high_so_far": out.loc[2, "today_high_so_far"],
    }
    print(generate_pine_levels(sample_levels, output_name="demo_levels"))
