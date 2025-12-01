# Session Levels (Yesterday / Today) — Python implementation

This module computes useful session levels for chart overlays:

- Yesterday High / Low / Close (full previous day)
- Today High / Low (so far, intraday cummax/cummin)

You can use these Python-produced levels directly to analyze data, or generate a Pine v5 script to paste into TradingView using `scripts/generate_pine_levels.py`.

How it works

1. `compute_session_levels`: groups data by day and shifts daily aggregates to obtain yesterday's levels. For intraday feeds it also computes cumulative high/low for the current day.
2. `generate_pine_levels`: takes a mapping of label -> price and creates a Pine v5 snippet that plots horizontal lines for those prices.

New in this repo: the generated Pine v5 script will place lines starting at the most recent bar (so they appear from the current working day onward) and includes `alertcondition()` hooks for crossings, making it easy to create TradingView alerts from the generated script.

Example — quick run:

```bash
python scripts/generate_pine_levels.py
```

This will create `pine/generated_levels.pine` from `sample_data/sample.csv`.

Intraday mode & timezone-aware sessions

If you want the demo or your own data to use timezone/exchange-specific session boundaries (so "yesterday" is computed relative to the exchange day and session start), use the `--intraday` mode and pass `--tz`, `--session-start` and `--session-end`.

Example (US equities / New York):

```bash
PYTHONPATH=$(pwd) .venv/bin/python scripts/fetch_and_plot.py --symbol AAPL --intraday --tz America/New_York --session-start 09:30 --session-end 16:00
```

This fetches 5-minute intraday bars for the last 2 days, computes yesterday's session high/low/close using the session window, computes today's open/high/low so far using only today's intraday bars, then plots only today's intraday chart with the session-level lines.

Automatic exchange detection

If you don't provide `--tz`, `--session-start` or `--session-end`, the script will attempt to detect a sensible timezone and session hours from the symbol using yfinance metadata (and fall back to default or full-day ranges where necessary). This works for common markets (NYSE/Nasdaq, LSE, JPX, ASX) and returns a reasonable default for other tickers when possible.
