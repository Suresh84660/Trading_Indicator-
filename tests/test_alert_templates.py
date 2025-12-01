from pathlib import Path
import json

from scripts.fetch_and_plot import generate_alert_templates


def test_generate_alert_templates(tmp_path):
    levels = {"yesterday_high": 100.0, "today_low_so_far": 90.5}
    out = tmp_path / "alerts.json"
    generate_alert_templates(levels, "SYMBOL", out)

    assert out.exists()
    data = json.loads(out.read_text())
    # expect 4 templates (2 per level)
    assert len(data) == 4
    # ensure message placeholders include {{close}}
    assert "{{close}}" in data[0]["message"] or "{close}" in data[0]["message"]
