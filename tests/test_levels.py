import pandas as pd

from indicator.levels import compute_session_levels, generate_pine_levels


def test_compute_session_levels_basic():
    df = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=4, freq="D"),
            "open": [1, 2, 3, 4],
            "high": [10, 12, 11, 13],
            "low": [8, 9, 9.5, 10],
            "close": [9, 11.5, 10.5, 12],
        }
    )

    out = compute_session_levels(df)
    # after first day, yesterday columns for the second day should match day 1 values
    assert out.iloc[1]["yesterday_high"] == 10
    assert out.iloc[1]["yesterday_low"] == 8
    assert out.iloc[1]["yesterday_close"] == 9
    # yesterday_open should be the open of the first day
    assert out.iloc[1]["yesterday_open"] == 1


def test_generate_pine_levels_returns_string():
    levels = {"yesterday_high": 100.0, "yesterday_low": 90.0}
    s = generate_pine_levels(levels, output_name="test_levels")
    assert "indicator('test_levels'" in s or "indicator(\"test_levels\"" in s


def test_generate_pine_levels_includes_alert_and_islast():
    levels = {"yesterday_high": 100.0, "yesterday_low": 90.0}
    s = generate_pine_levels(levels, output_name="test_levels")
    assert "barstate.islast" in s
    assert "alertcondition" in s


def test_session_grouping_with_timezone():
    # Create intraday-like rows around session boundary
    rows = [
        {"date": "2024-01-01 10:00:00", "high": 100, "low": 90, "close": 95},
        {"date": "2024-01-01 15:30:00", "high": 102, "low": 94, "close": 100},
        # Pre-session bar on Jan 2 should belong to Jan 1 session
        {"date": "2024-01-02 08:00:00", "high": 101, "low": 97, "close": 98},
        {"date": "2024-01-02 10:00:00", "high": 103, "low": 99, "close": 102},
    ]

    df = pd.DataFrame(rows)
    # add an 'open' column matching the 'close' of the prior record (simple synthetic)
    df["open"] = [90, 95, 97, 101]
    # Use America/New_York and session_start 09:30
    out = compute_session_levels(df, date_col="date", tz="America/New_York", session_start="09:30", keep_session_col=True)

    # For the latest row (session Jan 2), yesterday levels should reflect Jan 1 aggregates
    last = out.iloc[-1]
    assert last["yesterday_high"] == 102
    assert last["yesterday_low"] == 90
    assert last["yesterday_close"] == 100
    # The today_high_so_far for the latest session should be the max of today rows (103)
    assert last["today_high_so_far"] == 103
    # today's open should match the first open inside session for Jan 2 (we set to 101 for the only in-session row)
    assert last["today_open"] == 101
