# Worldwide E-commerce Trend Observatory

A Streamlit dashboard for source-attributed e-commerce market intelligence. It includes Google Trends, Google Ads Keyword Planner and Meta Ad Library connectors, SQLite persistence, keyword/ad observations, CSV import/export and explicit real/demo/user-supplied data labels.

## Run locally

Python 3.10–3.13 recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run main.py
```

## Configure provider credentials

Set secrets in Streamlit Community Cloud: **App → Settings → Secrets**. For local development, put the same keys in a private `.env` file (never commit it).

```toml
# Google Trends public interface: no API key; unofficial pytrends client
TRENDS_ENABLED = "true"
TRENDS_TIMEFRAME = "today 3-m"

# Meta Ad Library
META_ACCESS_TOKEN = "YOUR_META_ACCESS_TOKEN"
META_GRAPH_API_VERSION = "v27.0"

# Google Ads API OAuth
GOOGLE_ADS_CLIENT_ID = "YOUR_OAUTH_CLIENT_ID"
GOOGLE_ADS_CLIENT_SECRET = "YOUR_OAUTH_CLIENT_SECRET"
GOOGLE_ADS_REFRESH_TOKEN = "YOUR_OAUTH_REFRESH_TOKEN"
GOOGLE_ADS_CUSTOMER_ID = "1234567890"
# Optional, only when querying through a manager account
GOOGLE_ADS_LOGIN_CUSTOMER_ID = "1234567890"
GOOGLE_ADS_API_VERSION = "v26"
```

Restart the Streamlit app after changing secrets. Google Ads API access must be enabled for the Google Cloud project and the OAuth user must have access to the target Ads account. As of September 9, 2026, Google Ads API access levels are managed per Google Cloud project; a legacy developer token is not required by this connector.

Meta Ad Library access is subject to Meta's eligibility, identity checks, app configuration, permissions and regional rules. A token alone does not guarantee access to every commercial-ad query.

Google's official Trends API is currently an alpha with limited tester access. Unless your project has been accepted and Google has provided its alpha endpoint/authentication instructions, this app uses the public Trends interface through the unofficial `pytrends` client instead. This is not an official Google Trends API and may be rate-limited or changed by Google.

TikTok Creative Center does not provide a general public product-ad search API for this app; the dashboard must not present manual research links as collected API data.

## Deploy on Streamlit Community Cloud

1. Select this repository and branch `main`.
2. Set the app entrypoint to `main.py`.
3. Use Python 3.12.
4. Add credentials under App settings → Secrets using the TOML keys above.
5. Reboot the app after saving secrets.

## Data integrity

The dashboard separates provider-returned records from demo and user-supplied data. Google Trends interest is normalized relative interest, not absolute search volume. Sales are not inferred from search interest. Provider availability depends on credentials, approval, quotas, geography and provider terms.
