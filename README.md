# AAS Assignment 1 — Group 11
Synthetic enterprise L&D prototype. Python 3.10+.

## Run
```bash
python -m unittest -v
python pipeline.py
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
The CLI writes output/bronze.json, silver.json, quarantine.json, results.json, audit.json and pipeline.db. The UI demonstrates all three tracks and interactive disruption. No API keys. Do not use real HR data.

See [architecture report source](docs/architecture.md) and [submission checklist](docs/submission.md). Outputs are generated locally rather than fabricated. The interactive event is a preview; the CLI persists the default event. Weekly dates are buckets, not exact time slots.
