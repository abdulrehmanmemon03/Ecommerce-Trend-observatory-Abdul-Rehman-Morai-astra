from manager import ConnectorManager
from database import init_db
from estimator import estimate_sales

def test_provider_status_explains_unconfigured_sources():
    init_db()
    statuses=ConnectorManager().status()
    names={x["provider"] for x in statuses}
    assert {"google_trends_public_interface","google_ads_keyword_planner","meta_ad_library","tiktok_creative_center"} <= names
    assert all(x.get("status") for x in statuses)

def test_no_sales_estimate_from_search_interest_alone():
    assert estimate_sales(75,None,None,None)["status"]=="unavailable"
