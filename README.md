# Sentinel Analytics

Rank unusual sign-in activity in hourly summaries and review the underlying counts.

**Python 3.12** · **scikit-learn** · **Local web app + JSON API**

## Quick start

```bash
git clone https://github.com/Jadon0509/Sentinel-Log-Analytics.git
cd Sentinel-Log-Analytics
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python server.py
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`. Open [the dashboard](http://127.0.0.1:8102/). The app binds to loopback only. Use one trusted local operator. Do not expose the development server to a public network.

## Try it

Analyze `sample.csv` and switch to the review queue. The fixture has eight account-hour windows, two of which the model flags. Replace the text with your own **sanitized aggregates** or run `python app.py sample.csv` for JSON output.

## Data contract

One row per UTC hour and pseudonymous account. The header order must match the example. Counts are nonnegative integers. Duplicate windows are rejected. Up to 2,000 rows per request.

```csv
hour,account,success,failure,devices,regions
2026-02-01T08:00Z,acct-01,12,1,2,1
```

## How the review works

```mermaid
flowchart LR
A[Hourly CSV] --> B[Validate rows]
B --> C[Isolation Forest]
C --> D[Percentile ranking]
D --> E[Human review]
```

A deterministic generator builds 1,200 fictional reference windows. The Isolation Forest ranks each new window using four counts. Bars show percentile relative to the reference set. Review flags are statistical outliers, not evidence of compromise. Compare changes against approved travel, scheduled activity and support records. Treat all decisions as human review. No actions are taken against accounts.

There are no verified incident labels in this fixture. Real deployments would need representative per-population baselines, held-out labels, false-positive analysis and data retention controls. Do not submit raw security events or personal identifiers.

## API

```bash
curl http://127.0.0.1:8102/health
curl -X POST http://127.0.0.1:8102/api -H 'Content-Type: application/json' -d '{"action":"analyze","view":"review"}'
```

The dashboard and API share the same Python functions. Export JSON downloads the current result. The included tests use local fixtures and require no external service.

[Harshit Singh Jadon](https://jadon0509.github.io/) · [LinkedIn](https://www.linkedin.com/in/harshit-singh-jadon-3132b3226)
