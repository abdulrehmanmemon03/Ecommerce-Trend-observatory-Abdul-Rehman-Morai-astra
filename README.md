# Worldwide E-commerce Trend Observatory — Abdul Rehman Morai Repo

A runnable, low-budget market-intelligence application with provider adapters, persistent provenance, scheduled ingestion, manual collection, and explicit `real` / `estimated` / `user_supplied` / `unavailable` statuses.

## Data integrity guarantees

- **No synthetic dataset is seeded by default.** Set `SEED_DEMO_DATA=true` only if you deliberately want the original sample data.
- Existing records from Version 1 that were marked `source=demo` are migrated to `data_status=demo` and excluded from the default market APIs.
- Google Trends returns normalized relative interest (not absolute search volume). The current adapter uses `pytrends`, an unofficial client for the public Trends interface; it can be rate-limited or break when Google changes the interface. Google's official Trends API is currently a limited alpha; request access separately.
- Google Ads Keyword Planner uses the official Google Ads API and requires valid developer-token and OAuth credentials, account access, and quotas. Its search metrics are estimates/historical aggregates, not live query counts.
- Meta Ad Library uses the official Graph API endpoint and requires an access token and applicable permissions. Availability and query coverage vary by geography, ad type and Meta approval. A zero-result query is **not proof** that no ads are running.
- TikTok Creative Center is shown as unavailable because this project does not have a general public API for global competitor-ad lookup. No scraping is attempted.
- Competitor sales are not public in most cases. The app does not infer sales from Google Trends. Sales scenarios are only produced when a separate unit-demand proxy has been explicitly provided; they are labelled `estimated`, never `real`.
- API credentials remain server-side in `.env`; do not commit secrets.

## Included integrations

| Provider | Mode | Data | Requirements |
|---|---|---|---|
| Google Trends public interface | Public web interface via pytrends (unofficial) | Relative interest over time by country | Internet access; rate limits apply |
| Google Ads Keyword Planner | Official API | Historical average monthly searches, CPC, competition | Developer token + OAuth client/refresh token + customer ID |
| Meta Ad Library | Official Graph API | Public ad records and snapshot metadata | Access token and permissions; geographic limitations |
| TikTok Creative Center | Not connected | Explicitly unavailable status | Manual research only until supported access exists |

## Quick start

Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Windows: copy .env.example .env
uvicorn app.main:app --reload
```

Open:
- Dashboard: http://127.0.0.1:8000
- Interactive API docs: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/health
- Provider status: http://127.0.0.1:8000/api/providers/status
- Provider run history: http://127.0.0.1:8000/api/providers/runs

SQLite is created at `data/observatory.db`. Country reference rows are initialized without generating product or market observations.

## Configure integrations

### Google Trends

Enabled by default. The current connector uses `pytrends` against Google's public Trends interface, not an official API. Change `TRENDS_TIMEFRAME` (examples: `today 1-m`, `today 3-m`, `today 12-m`) and `PRODUCT_TERMS` in `.env`. Google Trends index values are normalized 0–100-style relative interest and **must not be displayed as absolute search volume**. The official Trends API alpha is limited-access; see [Google's official documentation](https://developers.google.com/search/apis/trends).

### Google Ads Keyword Planner

Set all of the following in `.env`:

```dotenv
GOOGLE_ADS_DEVELOPER_TOKEN=...
GOOGLE_ADS_CLIENT_ID=...
GOOGLE_ADS_CLIENT_SECRET=...
GOOGLE_ADS_REFRESH_TOKEN=...
GOOGLE_ADS_CUSTOMER_ID=1234567890
GOOGLE_ADS_LOGIN_CUSTOMER_ID=1234567890  # optional for manager accounts
GOOGLE_ADS_API_VERSION=v26
```

The API connector requests keyword historical metrics for supported geo targets. Access level, developer token approval, billing/account setup, quota and API version affect availability. The provider may return no data or an authorization error until access is configured. See [Google Ads Keyword Planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview).

### Meta Ad Library

Set `META_ACCESS_TOKEN` to a token with the access required for the Ad Library endpoint. `META_GRAPH_API_VERSION` is configurable. Meta may restrict API access, ad categories, or geographic coverage. The app stores the public source/snapshot URL, advertiser, headline, and observed delivery state where returned. It does not estimate spend or reach when not provided.

### TikTok

No unofficial scraping is performed. The source-status API reports the integration as unavailable and explains why. Add a connector only if you have a supported/approved API or licensed data source.

## Collection and scheduling

- Automatic background collection is enabled by default and runs every `INGEST_INTERVAL_HOURS` (default 12).
- Manual collection: click **Run collection now** in Data Management, or call:

```bash
curl -X POST http://127.0.0.1:8000/api/providers/run \\
  -H 'Content-Type: application/json' \\
  -d '{"countries":["US","GB","DE","IT"],"terms":["portable blender","pet water fountain"]}'
```

- `GET /api/providers/status` shows source state, last attempt and last successful collection.
- `GET /api/providers/runs` shows collection history and per-run outcomes.
- `POST /api/providers/run` queues collection in a FastAPI background task. You can pass `terms_by_country`, for example `{"terms_by_country":{"DE":["tragbarer mixer"],"IT":["frullatore portatile"]}}`, to use localized terms for selected markets. The scheduler avoids overlapping runs within one process.
- Set `SCHEDULER_ENABLED=false` to disable scheduled collection and use manual runs only.

The scheduler runs inside the web process. For multi-worker or production deployments, move it to a dedicated worker/scheduler process to avoid duplicate schedules.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health and data-mode check |
| GET | `/api/countries` | Supported countries |
| GET | `/api/overview` | Non-demo overview |
| GET | `/api/products` | Product/country signals + sales estimate status |
| GET | `/api/products/{id}` | Product observations, keywords and ads |
| GET | `/api/keywords` | Search/keyword observations |
| GET | `/api/ads` | Public ad observations |
| GET | `/api/trends/history` | Historical real trend index chart data |
| GET | `/api/providers/status` | Provider availability and timestamps |
| GET | `/api/providers/runs` | Ingestion history |
| POST | `/api/providers/run` | Trigger collection |
| POST | `/api/products` | Add a product to track |
| POST | `/api/observations` | Add user-supplied observation |
| POST | `/api/keywords` | Add user-supplied keyword record |
| POST | `/api/ads` | Add user-supplied ad record |
| POST | `/api/import/observations` | Import CSV (records labelled user-supplied) |
| GET | `/api/export/products.csv` | Export product intelligence |

## Data statuses

- `real`: returned by a configured provider; includes provider and collection timestamp.
- `estimated`: a calculation or scenario based on an explicitly supplied proxy; not observed sales.
- `user_supplied`: manually entered or imported; not independently verified.
- `demo`: sample data; excluded from default APIs.
- `unavailable`: provider is not configured, not accessible, or no usable signal exists. Provider status includes the reason.

A provider query returning no matching ad rows does not automatically create a `not_found` ad record. It remains a no-result observation in provider run history; this avoids treating incomplete public coverage as proof of absence.

## Tests

```bash
pytest -q
```

## Docker

```bash
cp .env.example .env  # Windows: copy .env.example .env
docker compose up --build
```

For production, use PostgreSQL, a dedicated scheduler worker, authentication, rate limiting, secret management, database migrations, monitoring and backups. Review every provider's current terms and data licensing before commercial redistribution.
