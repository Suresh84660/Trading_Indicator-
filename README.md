# TradingView Indicator Example (Python + Pine v5)

This repository demonstrates building a simple trading indicator in Python and integrating it with TradingView.

Features
- Python implementation of RSI + EMA combined signal
- Unit tests (pytest)
- Sample CSV price data for quick testing
- CLI runner to compute signals locally
- Pine v5 script that you can paste into TradingView
- Minimal Flask webhook server example to receive TradingView alerts

- Clone the repo and try the Python implementation, Pine script and webhook example.

Quick start

1. Create and activate a virtual environment (macOS / zsh):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Run the sample runner which computes the indicator on `sample_data/sample.csv`:

```bash
python scripts/run.py
```

3. Start the example webhook receiver (for local TradingView tests):
5. Test a sample alert (from another terminal while webhook server is running):

```bash
python scripts/send_alert.py
```

This posts `examples/alert_example.json` to the webhook receiver and prints the response.

```bash
python webhook/server.py
# sends server logs to stdout on port 5000
```

4. Run tests:

```bash
python -m pytest -q
```

CI & Test Coverage
------------------

This repository includes a GitHub Actions workflow (.github/workflows/python-package.yml) that runs tests on push and pull requests for Python 3.11 and 3.12 and collects test coverage via pytest-cov. The workflow will upload a `coverage.xml` artifact for each run and can optionally upload coverage to Codecov using the `CODECOV_TOKEN` secret.

Run coverage locally:

```bash
# run tests and write coverage.xml
PYTHONPATH=$(pwd) .venv/bin/python -m pytest --cov=indicator --cov-report=xml -q

# You'll get a coverage.xml file in the repository root which CI also uploads as an artifact.
```

Optional badges
----------------

If you want to display status badges in this README, add the Actions workflow and (optionally) Codecov badges for your repository. Example placeholders:

```md
![CI](https://github.com/<OWNER>/<REPO>/actions/workflows/python-package.yml/badge.svg)
![Codecov](https://codecov.io/gh/<OWNER>/<REPO>/branch/main/graph/badge.svg)
```

Replace `<OWNER>` and `<REPO>` with your GitHub account and repository name. If you enable Codecov usage, add a repository secret named `CODECOV_TOKEN` so the workflow can upload coverage reports.

Where to put the Pine script
- Open `pine/indicator.pine` and copy its contents into TradingView's Pine Script editor.

Webhook example
- Add a TradingView alert and set the "Webhook URL" to the Flask server (e.g., `http://127.0.0.1:5000/webhook`). Use a JSON message body (see `docs/tradingview_integration.md`).

Security & storage
- Protect your webhook endpoints by setting `WEBHOOK_SECRET` as an environment variable (or in a `.env` file). When `WEBHOOK_SECRET` is set the server will verify HMAC-SHA256 signatures provided either via the `X-Signature` header or a `sig` query parameter.
- Received alerts are persisted to `webhook/alerts.db` (SQLite) for demonstration; consider using a production-grade datastore and auth in a real deployment.

Example: sign and POST local example payload with curl (safer to run locally)

```bash
# Create a signature using the helper
WEBHOOK_SECRET=change_this
SIG=$(python scripts/sign_payload.py examples/alert_example.json --secret "$WEBHOOK_SECRET")

# Use query param (TradingView friendly) or header
curl -X POST -H "Content-Type: application/json" --data @examples/alert_example.json "http://127.0.0.1:5000/webhook?sig=$SIG"

# Or with header
curl -X POST -H "Content-Type: application/json" -H "X-Signature: $SIG" --data @examples/alert_example.json http://127.0.0.1:5000/webhook
```

Files to explore
- `indicator/core.py` - Python implementation: RSI + EMA + example signal logic
- `pine/indicator.pine` - Pine v5 translation you can paste into TradingView
- `webhook/server.py` - Flask receiver for alert webhooks with optional HMAC verification and SQLite persistence
- `tests/test_indicator.py` - Pytest unit tests for the indicator
 - `indicator/levels.py` - Compute yesterday/today session levels and generate Pine code from Python
 - `indicator/levels.py` - Compute yesterday/today session levels including today's opening price and generate Pine code from Python
 - `scripts/generate_pine_levels.py` - Helper to create `pine/generated_levels.pine` from CSV data
 - `docs/levels.md` - Explanation and usage for session levels generator

Alert templates
- When running `--intraday`, `scripts/fetch_and_plot.py` now creates `outputs/<SYMBOL>_alert_templates.json` containing pre-filled alert bodies you can copy into TradingView's alert body (these contain placeholders like `{{close}}`).
 - When running `--intraday`, `scripts/fetch_and_plot.py` now creates `outputs/<SYMBOL>_alert_templates.json` containing pre-filled alert bodies you can copy into TradingView's alert body (these contain placeholders like `{{close}}`). These templates now include today's opening price alerts as well.

Intraday / timezone-aware notes
- The intraday demo (`scripts/fetch_and_plot.py --intraday`) supports `--tz`, `--session-start` and `--session-end` so you can compute "yesterday" and "today so far" relative to the exchange timezone and trading hours. This ensures levels come only from yesterday and today and plotted charts show only the current trading day's bars.
	- If you don't pass `--tz` (or session hours) the script attempts to auto-detect timezone and session hours for the symbol using yfinance metadata (examples: NYSE/Nasdaq -> America/New_York 09:30-16:00). These defaults are reasonable but overridable via CLI.

1. Run the Python tests and experiment with the Python indicator
2. Paste the `pine/indicator.pine` into TradingView's Pine Script editor to run the indicator on charts directly
3. Configure TradingView alerts to send webhooks to the sample Flask server when your alerts fire

See the files and examples in this repo for more details.
