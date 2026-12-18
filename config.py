import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def _setting(name, default=""):
    """Read environment/.env first, then Streamlit Community Cloud secrets."""
    value = os.getenv(name)
    if value is not None:
        return value
    try:
        import streamlit as st
        value = st.secrets.get(name, default)
    except Exception:
        value = default
    return value


def _enabled(name, default="false"):
    return str(_setting(name, default)).strip().lower() in {"1", "true", "yes", "on"}


APP_NAME = str(_setting("APP_NAME", "Worldwide E-commerce Trend Observatory"))
DATABASE_PATH = str(_setting("DATABASE_PATH", str(ROOT / "data" / "observatory.db")))
SEED_DEMO_DATA = _enabled("SEED_DEMO_DATA")
SCHEDULER_ENABLED = _enabled("SCHEDULER_ENABLED", "true")
INGEST_INTERVAL_HOURS = max(1, int(_setting("INGEST_INTERVAL_HOURS", "12")))
REQUEST_TIMEOUT = float(_setting("REQUEST_TIMEOUT", "25"))

# Google Trends: pytrends is an unofficial client for the public Trends interface.
TRENDS_ENABLED = _enabled("TRENDS_ENABLED", "true")
TRENDS_TIMEFRAME = str(_setting("TRENDS_TIMEFRAME", "today 3-m"))
TRENDS_GEO = str(_setting("TRENDS_GEO", ""))

# Google Ads API (official; requires developer token and OAuth credentials).
GOOGLE_ADS_DEVELOPER_TOKEN = str(_setting("GOOGLE_ADS_DEVELOPER_TOKEN", ""))
GOOGLE_ADS_CLIENT_ID = str(_setting("GOOGLE_ADS_CLIENT_ID", ""))
GOOGLE_ADS_CLIENT_SECRET = str(_setting("GOOGLE_ADS_CLIENT_SECRET", ""))
GOOGLE_ADS_REFRESH_TOKEN = str(_setting("GOOGLE_ADS_REFRESH_TOKEN", ""))
GOOGLE_ADS_CUSTOMER_ID = str(_setting("GOOGLE_ADS_CUSTOMER_ID", "")).replace("-", "")
GOOGLE_ADS_LOGIN_CUSTOMER_ID = str(_setting("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "")).replace("-", "")
GOOGLE_ADS_API_VERSION = str(_setting("GOOGLE_ADS_API_VERSION", "v26"))

# Meta Ad Library API. Availability depends on Meta's access approval and regional rules.
META_ACCESS_TOKEN = str(_setting("META_ACCESS_TOKEN", ""))
META_GRAPH_API_VERSION = str(_setting("META_GRAPH_API_VERSION", "v23.0"))

# Product seed terms can be changed without code edits.
_terms = _setting(
    "PRODUCT_TERMS",
    "portable blender,led skincare mask,pet water fountain,mini thermal printer,air fryer liners",
)
PRODUCT_TERMS = [x.strip() for x in str(_terms).split(",") if x.strip()]
