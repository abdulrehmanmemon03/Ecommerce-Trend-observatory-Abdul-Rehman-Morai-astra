import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass
APP_NAME = os.getenv("APP_NAME", "Worldwide E-commerce Trend Observatory")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(ROOT / "data" / "observatory.db"))
SEED_DEMO_DATA = os.getenv("SEED_DEMO_DATA", "false").lower() in {"1", "true", "yes"}
SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "true").lower() in {"1", "true", "yes"}
INGEST_INTERVAL_HOURS = max(1, int(os.getenv("INGEST_INTERVAL_HOURS", "12")))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "25"))

# Google Trends: pytrends is an unofficial client for the public Trends interface.
TRENDS_ENABLED = os.getenv("TRENDS_ENABLED", "true").lower() in {"1", "true", "yes"}
TRENDS_TIMEFRAME = os.getenv("TRENDS_TIMEFRAME", "today 3-m")
TRENDS_GEO = os.getenv("TRENDS_GEO", "")

# Google Ads API (official; requires developer token and OAuth credentials).
GOOGLE_ADS_DEVELOPER_TOKEN = os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN", "")
GOOGLE_ADS_CLIENT_ID = os.getenv("GOOGLE_ADS_CLIENT_ID", "")
GOOGLE_ADS_CLIENT_SECRET = os.getenv("GOOGLE_ADS_CLIENT_SECRET", "")
GOOGLE_ADS_REFRESH_TOKEN = os.getenv("GOOGLE_ADS_REFRESH_TOKEN", "")
GOOGLE_ADS_CUSTOMER_ID = os.getenv("GOOGLE_ADS_CUSTOMER_ID", "").replace("-", "")
GOOGLE_ADS_LOGIN_CUSTOMER_ID = os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "").replace("-", "")
GOOGLE_ADS_API_VERSION = os.getenv("GOOGLE_ADS_API_VERSION", "v26")

# Meta Ad Library API. Availability depends on Meta's access approval and regional rules.
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "")
META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v23.0")

# Product seed terms can be changed without code edits.
PRODUCT_TERMS = [x.strip() for x in os.getenv(
    "PRODUCT_TERMS", "portable blender,led skincare mask,pet water fountain,mini thermal printer,air fryer liners"
).split(",") if x.strip()]
