"""Generate a Pine v5 script for session levels from sample or real data.

This script reads CSV OHLC data, computes yesterday/today session levels and writes a Pine script file
to `pine/generated_levels.pine` which you can copy to TradingView.
"""
from pathlib import Path
import pandas as pd

from indicator.levels import compute_session_levels, generate_pine_levels


DATA_PATH = Path(__file__).parents[1] / "sample_data" / "sample.csv"
OUT_PINE = Path(__file__).parents[1] / "pine" / "generated_levels.pine"


def main(csv_path: Path | None = None, out_path: Path | None = None):
    csv = csv_path or DATA_PATH
    out = out_path or OUT_PINE
    df = pd.read_csv(csv, parse_dates=["date"]) if csv.exists() else pd.DataFrame()
    if df.empty:
        print("No data available in", csv)
        return
    df2 = compute_session_levels(df)

    # pick the last row (latest timestamp) to produce today's levels
    last = df2.iloc[-1]
    levels = {
        "yesterday_high": last["yesterday_high"],
        "yesterday_low": last["yesterday_low"],
        "yesterday_close": last["yesterday_close"],
        "today_high_so_far": last["today_high_so_far"],
        "today_low_so_far": last["today_low_so_far"],
    }

    pine_code = generate_pine_levels(levels, output_name=f"levels_{last['date']}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(pine_code)
    print("Wrote Pine script to", out)


if __name__ == "__main__":
    main()
