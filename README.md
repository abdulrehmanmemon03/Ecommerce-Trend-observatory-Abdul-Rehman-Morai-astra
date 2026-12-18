# Worldwide E-commerce Trend Observatory

A Streamlit dashboard for source-attributed e-commerce market intelligence. It retains Google Trends, Google Ads Keyword Planner and Meta Ad Library connectors, SQLite persistence, keyword/ad observations, CSV import/export and explicit real/demo/user-supplied data labels.

## Run locally

Python 3.10–3.13 recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run main.py
```

## Deploy on Streamlit Community Cloud

1. Select this repository and branch.
2. Set the app entrypoint to `main.py`.
3. Use Python 3.12 in Advanced settings (or another supported runtime compatible with the dependencies).
4. Add provider credentials in App settings → Secrets. The application reads environment variables and `.env` locally.
5. Deploy.

Example secrets (only add the credentials you actually have):

```toml
TRENDS_ENABLED = "true"
TRENDS_TIMEFRAME = "today 3-m"
PRODUCT_TERMS = "portable blender,led skincare mask,pet water fountain"
GOOGLE_ADS_DEVELOPER_TOKEN = ""
GOOGLE_ADS_CLIENT_ID = ""
GOOGLE_ADS_CLIENT_SECRET = ""
GOOGLE_ADS_REFRESH_TOKEN = ""
GOOGLE_ADS_CUSTOMER_ID = ""
GOOGLE_ADS_LOGIN_CUSTOMER_ID = ""
META_ACCESS_TOKEN = ""
```

Do not commit real credentials. Google Ads requires an approved developer token and OAuth credentials. Meta Ad Library API availability depends on permissions and regional rules. Google Trends uses pytrends against the public interface and may be rate limited.

## Features

- Overview of non-demo market observations and provider health.
- Product/country intelligence, trend history and opportunity scoring.
- Keyword observations and public ad-library records.
- Manual provider collection by market and product terms.
- Add products, import observation CSVs and export product intelligence.
- SQLite data provenance, with real, demo and user-supplied records kept separate.
- Sales estimates remain unavailable unless an explicit unit-demand proxy is supplied; search interest alone is not treated as sales.

## Data and deployment notes

The database is stored at `data/observatory.db` by default. Streamlit Community Cloud's local filesystem is not a durable database service; data may be lost when the app restarts or redeploys. Use an external persistent database/storage service if long-term hosted history is required. Set `DATABASE_PATH` to a persistent mounted location where supported.

Set `SEED_DEMO_DATA=true` only if you deliberately want sample/demo records. The default is false.

## Tests

```bash
pytest -q
```
