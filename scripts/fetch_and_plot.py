"""Fetch real market data, compute session levels, plot, and generate Pine script.

Usage examples (from project root with venv activated):

PYTHONPATH=$(pwd) .venv/bin/python scripts/fetch_and_plot.py --symbol AAPL --days 60

Outputs will be written to `outputs/{symbol}_levels.png` and `pine/generated_levels_{symbol}.pine`.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import logging

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import yfinance as yf

from indicator.levels import compute_session_levels, generate_pine_levels
from indicator.exchanges import detect_exchange_session


OUT_DIR = Path(__file__).parents[1] / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def fetch_daily_history(symbol: str, days: int = 90) -> pd.DataFrame:
    """Fetch daily OHLC data for symbol using yfinance."""
    ticker = yf.Ticker(symbol)
    df = ticker.history(period=f"{days}d", interval="1d", actions=False)
    if df.empty:
        raise RuntimeError("No data returned from yfinance for symbol=" + symbol)
    # ensure required columns and reset index which holds the dates
    df = df.reset_index()
    df = df.rename(columns={"Date": "date", "Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
    return df[["date", "open", "high", "low", "close", "volume"]]


def plot_with_levels(df: pd.DataFrame, symbol: str, out_path: Path) -> None:
    """Plot price series with horizontal session-level lines.

    - We'll plot the close prices and overlay yesterday/today horizontal lines computed by compute_session_levels.
    - The latest day's levels will be drawn with labels.
    """
    df = compute_session_levels(df, date_col="date")
    df = df.sort_values("date")

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(df["date"], df["close"], label="close", color="black")

    # Use the most recent date to get yesterday/today levels
    latest = df.iloc[-1]
    levels = {
        "yesterday_high": latest["yesterday_high"],
        "yesterday_low": latest["yesterday_low"],
        "yesterday_close": latest["yesterday_close"],
        "today_high_so_far": latest["today_high_so_far"],
        "today_low_so_far": latest["today_low_so_far"],
    }

    # Plot horizontal lines across the x limits of the plot
    xmin, xmax = ax.get_xlim()
    for label, price in levels.items():
        if pd.isna(price):
            continue
        if label == "today_open":
            color = "#2f6fbf"
            ax.hlines(y=price, xmin=df["date"].min(), xmax=df["date"].max(), linestyles="-", linewidth=1.8, label=f"{label}: {price}", colors=color)
            ax.annotate(f"{label}: {price:.4g}", xy=(df["date"].max(), price), xytext=(6, 0), textcoords="offset points", va="center", ha="left", fontsize=9, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, alpha=0.95))
            continue
        ax.hlines(y=price, xmin=df["date"].min(), xmax=df["date"].max(), linestyles="--", linewidth=1.6, label=f"{label}: {price}")

    ax.set_title(f"{symbol} — Close price and session levels (latest)")
    ax.set_xlabel("Date")
    ax.set_ylabel("Price")
    ax.legend(loc="best")
    ax.grid(True)

    # prettify dates
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
    fig.autofmt_xdate()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", dpi=150)
    plt.close(fig)


def plot_intraday_with_levels(df: pd.DataFrame, symbol: str, out_path: Path, levels: dict) -> None:
    """Plot intraday-only dataframe and overlay session levels which will be drawn across today's range only.

    df should contain at least columns: date (datetime), close, high, low
    """
    if df.empty:
        raise RuntimeError("No intraday data to plot")

    # unify column names
    cols = {c.lower(): c for c in df.columns}
    date_col = cols.get("date", cols.get("datetime", "date"))
    close_col = cols.get("close", "close")

    fig, ax = plt.subplots(figsize=(14, 6))
    ax.plot(df[date_col], df[close_col], label="close (intraday)", color="#111111", linewidth=1.1)

    # Add a filled area for price range to improve readability
    ax.fill_between(df[date_col], df[close_col], alpha=0.03, color="#111111")

    xmin = df[date_col].min()
    xmax = df[date_col].max()

    # Differentiate yesterday vs today lines visually
    for label, price in levels.items():
        if price is None:
            continue
        if label == "today_open":
            # show today's opening level as a solid blue line with label
            color = "#2f6fbf"
            ax.hlines(y=price, xmin=xmin, xmax=xmax, linestyles="-", linewidth=1.8, label=f"{label}: {price}", colors=color)
            ax.annotate(f"{label}: {price:.4g}", xy=(xmax, price), xytext=(6, 0), textcoords="offset points", va="center", ha="left", fontsize=9, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, alpha=0.95))
            continue
        if label.startswith("yesterday"):
            color = "#d65454"  # reddish for yesterday
            style = (0, (5, 3))
        else:
            color = "#2b9d63"  # greenish for today
            style = (0, (3, 2))
        ax.hlines(y=price, xmin=xmin, xmax=xmax, linestyles="--", linewidth=1.6, label=f"{label}: {price}", colors=color)
        # annotate on the right of the plot so values are readable
        ax.annotate(f"{label}: {price:.4g}", xy=(xmax, price), xytext=(6, 0), textcoords="offset points", va="center", ha="left", fontsize=9, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=color, alpha=0.8))

    ax.set_title(f"{symbol} — Intraday (today) close and session levels")
    ax.set_xlabel("Time")
    ax.set_ylabel("Price")
    ax.legend(loc="best")
    ax.grid(True)

    # show HH:MM for intraday
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
    # Improve legend and fonts
    ax.legend(loc="upper left", fontsize=9)
    ax.tick_params(axis='x', labelrotation=0)
    ax.grid(color="#dfe6e9", linestyle="-", linewidth=0.7)
    fig.autofmt_xdate()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight", dpi=150, facecolor="white")
    plt.close(fig)


def generate_alert_templates(levels_map: dict, symbol: str, out_path: Path):
    """Generate JSON templates for alerts for each level.

    Each level will produce two templates (cross above / cross below). The messages use
    TradingView placeholders for `close` so you can paste the JSON into the alert body.
    """
    import json as _json

    templates = []
    for label, price in levels_map.items():
        templates.append({
            "condition": f"cross_up_{label}",
            "title": f"Crossed above {label}",
            "message": f"{{\"symbol\": \"{symbol}\", \"level\": \"{label}\", \"direction\": \"above\", \"level_price\": {price}, \"price\": {{close}}}}",
        })
        templates.append({
            "condition": f"cross_down_{label}",
            "title": f"Crossed below {label}",
            "message": f"{{\"symbol\": \"{symbol}\", \"level\": \"{label}\", \"direction\": \"below\", \"level_price\": {price}, \"price\": {{close}}}}",
        })

    out_path.write_text(_json.dumps(templates, indent=2))
    logging.info("Wrote alert templates to %s", out_path)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", required=True, help="Ticker symbol to fetch, e.g. AAPL")
    parser.add_argument("--days", type=int, default=60, help="Number of past days to fetch (default 60)")
    parser.add_argument("--intraday", action="store_true", help="Fetch intraday data (default 5m) for the last 2 days and plot only today's bars")
    parser.add_argument("--interval", type=str, default="5m", help="Intraday interval to fetch when --intraday (e.g. 1m, 5m, 15m, 30m). Default 5m")
    parser.add_argument("--out_png", type=str, default=None, help="Optional PNG filename to write")
    parser.add_argument("--out_pine", type=str, default=None, help="Optional Pine filename to write")
    parser.add_argument("--tz", type=str, default=None, help="Timezone name (e.g. America/New_York) for session grouping when intraday")
    parser.add_argument("--session-start", type=str, default="09:30", help="Session start time (HH:MM) in timezone for grouping, default 09:30")
    parser.add_argument("--session-end", type=str, default="16:00", help="Session end time (HH:MM) in timezone for grouping, default 16:00")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO)

    if args.intraday:
        # Fetch intraday (5m) for the last two calendar days to include yesterday + today
        ticker = yf.Ticker(args.symbol)
        intraday_df = ticker.history(period="2d", interval=args.interval, actions=False).reset_index()
        if intraday_df.empty:
            raise RuntimeError("No intraday data available for symbol=" + args.symbol)

        # Also fetch daily summary to get yesterday's close/high/low
        daily = ticker.history(period="3d", interval="1d", actions=False).reset_index()
        if daily.empty or len(daily) < 2:
            raise RuntimeError("Not enough daily data to compute yesterday's levels for=" + args.symbol)

        # compute session-levels using daily (yesterday) and intraday (today)
        # join intraday and daily so compute_session_levels can operate.
        # But we will compute yesterday levels from `daily` and derive today's highs from intraday_df.
        df = intraday_df.rename(columns={"Datetime": "date", "Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
        df["date"] = pd.to_datetime(df["date"]) if "date" in df.columns else df["Datetime"]

        # get yesterday row
        y_row = daily.iloc[-2]
        yesterday_high = float(y_row["High"])
        yesterday_low = float(y_row["Low"])
        yesterday_close = float(y_row["Close"])

        # Auto-detect tz/session if not provided. If the user supplied tz or session times explicitly,
        # their values will be used and detection will not override them.
        if (not args.tz) or (args.session_start == "09:30" and args.session_end == "16:00"):
            detected = detect_exchange_session(args.symbol)
            if detected:
                tz_detected, ss, se = detected
                logging.info("Auto-detected session for %s: tz=%s start=%s end=%s", args.symbol, tz_detected, ss, se)
                if not args.tz:
                    args.tz = tz_detected
                if args.session_start == "09:30":
                    args.session_start = ss
                if args.session_end == "16:00":
                    args.session_end = se

        # Use compute_session_levels to calculate yesterday/today using the provided timezone and session start
        df = compute_session_levels(df, date_col="date", tz=args.tz, session_start=args.session_start, session_end=args.session_end, keep_session_col=True)

        # identify the session for the latest timestamp
        # session column is available as `_session_day`
        session_days = df["_session_day"].dropna().unique()
        # choose the latest session day (the highest date)
        today_session = max(session_days)
        today_rows = df[df["_session_day"] == today_session]
        if today_rows.empty:
            raise RuntimeError("No intraday bars for today for symbol=" + args.symbol)
        today_high_so_far = float(today_rows["high"].max())
        today_low_so_far = float(today_rows["low"].min())

        # Put fields in consistent names
        # ensure columns 'date','close','high','low' exist
        if "Close" in df.columns:
            df = df.rename(columns={"Close": "close", "High": "high", "Low": "low"})

        # limit plotted df to today's bars only
        plot_df = today_rows.copy()

        # Prepare levels mapping
        levels = {
            "yesterday_high": yesterday_high,
            "yesterday_low": yesterday_low,
            "yesterday_close": yesterday_close,
            "today_open": float(today_rows["open"].iloc[0]) if "open" in today_rows.columns else None,
            "today_high_so_far": today_high_so_far,
            "today_low_so_far": today_low_so_far,
        }

        # use intraday plotted dataframe for plotting
        plot_df = plot_df.sort_values("date")

        png = Path(args.out_png) if args.out_png else OUT_DIR / f"{args.symbol}_intraday_levels.png"
        # call a new helper to plot intraday-only data
        plot_intraday_with_levels(plot_df, args.symbol, png, levels)

        # also write pine using these levels
        pine_out = Path(args.out_pine) if args.out_pine else Path(__file__).parents[1] / "pine" / f"generated_levels_{args.symbol}.pine"
        pine_code = generate_pine_levels(levels, output_name=f"levels_{args.symbol}")
        pine_out.parent.mkdir(parents=True, exist_ok=True)
        pine_out.write_text(pine_code)
        logging.info("Saved intraday plot to %s and wrote pine script to %s", png, pine_out)
        # also produce pre-filled alert JSON templates for each alertcondition so it's easy to paste into TradingView
        # also produce pre-filled alert JSON templates for each alertcondition so it's easy to paste into TradingView
        def generate_alert_templates(levels_map: dict, symbol: str, out_path: Path):
            templates = []
            for label, price in levels_map.items():
                # message uses TradingView placeholders like {{close}} for dynamic fields
                templates.append({
                    "condition": f"cross_up_{label}",
                    "title": f"Crossed above {label}",
                    "message": f"{{\"symbol\": \"{symbol}\", \"level\": \"{label}\", \"direction\": \"above\", \"level_price\": {price}, \"price\": {{close}}}}",
                })
                templates.append({
                    "condition": f"cross_down_{label}",
                    "title": f"Crossed below {label}",
                    "message": f"{{\"symbol\": \"{symbol}\", \"level\": \"{label}\", \"direction\": \"below\", \"level_price\": {price}, \"price\": {{close}}}}",
                })

            out_path.write_text(_json.dumps(templates, indent=2))
            logging.info("Wrote alert templates to %s", out_path)

        # create templates
        out_alerts = OUT_DIR / f"{args.symbol}_alert_templates.json"
        import json as _json
        generate_alert_templates(levels, args.symbol, out_alerts)
        return

    df = fetch_daily_history(args.symbol, days=args.days)
    logging.info("Fetched %s rows for %s", len(df), args.symbol)

    png = Path(args.out_png) if args.out_png else OUT_DIR / f"{args.symbol}_levels.png"
    plot_with_levels(df, args.symbol, png)
    logging.info("Saved plot to %s", png)

    latest = compute_session_levels(df).iloc[-1]
    levels = {
        "yesterday_high": latest["yesterday_high"],
        "yesterday_low": latest["yesterday_low"],
        "yesterday_close": latest["yesterday_close"],
        "today_open": float(latest["today_open"]) if "today_open" in latest and not pd.isna(latest["today_open"]) else None,
        "today_high_so_far": latest["today_high_so_far"],
        "today_low_so_far": latest["today_low_so_far"],
    }

    pine_out = Path(args.out_pine) if args.out_pine else Path(__file__).parents[1] / "pine" / f"generated_levels_{args.symbol}.pine"
    pine_code = generate_pine_levels(levels, output_name=f"levels_{args.symbol}")
    pine_out.parent.mkdir(parents=True, exist_ok=True)
    pine_out.write_text(pine_code)
    logging.info("Wrote pine script to %s", pine_out)


if __name__ == "__main__":
    main()
