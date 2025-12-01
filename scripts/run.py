"""Simple CLI runner to compute and print signals from sample data."""
from pathlib import Path
import pandas as pd

from indicator import compute_signals


def main():
    csv = Path(__file__).parents[1] / "sample_data" / "sample.csv"
    df = pd.read_csv(csv, parse_dates=["date"])
    df = compute_signals(df, close_col="close")
    print(df[["date", "close", "rsi", "ema", "signal"]])


if __name__ == "__main__":
    main()
