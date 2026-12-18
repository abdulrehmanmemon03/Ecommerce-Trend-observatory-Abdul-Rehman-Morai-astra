from datetime import datetime, timezone
import time
import json
import requests
from .base import BaseConnector, ConnectorResult
from ..config import META_ACCESS_TOKEN, META_GRAPH_API_VERSION, REQUEST_TIMEOUT

class MetaAdLibraryConnector(BaseConnector):
    provider = "meta_ad_library"
    def run(self, terms: list[str], countries: list[str]) -> ConnectorResult:
        if not META_ACCESS_TOKEN:
            return ConnectorResult(self.provider, "unavailable", message="META_ACCESS_TOKEN is not configured. Meta API access/permissions may be restricted by region and account approval.")
        rows, errors = [], []
        for country in countries:
            for term in terms[:3]:
                url = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/ads_archive"
                params = {"access_token": META_ACCESS_TOKEN, "ad_reached_countries": json.dumps([country]),
                          "ad_type": "ALL", "search_terms": term, "fields": "id,page_name,ad_creative_bodies,ad_creative_link_titles,ad_snapshot_url,ad_delivery_start_time,ad_delivery_stop_time,publisher_platforms",
                          "limit": 25}
                try:
                    response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
                    response.raise_for_status()
                    payload = response.json()
                    if payload.get("error"):
                        raise RuntimeError(payload["error"].get("message", "Meta API error"))
                    for ad in payload.get("data", []):
                        rows.append({"country_code": country, "query": term, "ad_id": ad.get("id"),
                            "advertiser": ad.get("page_name", ""),
                            "headline": " ".join(ad.get("ad_creative_link_titles", []) or [])[:500],
                            "creative_text": " ".join(ad.get("ad_creative_bodies", []) or [])[:2000],
                            "snapshot_url": ad.get("ad_snapshot_url", ""),
                            "ad_library_url": ad.get("ad_library_url") or ad.get("ad_snapshot_url", ""),
                            "delivery_start": ad.get("ad_delivery_start_time"),
                            "delivery_stop": ad.get("ad_delivery_stop_time"),
                            "platforms": ad.get("publisher_platforms", []),
                            "status": "active" if not ad.get("ad_delivery_stop_time") else "inactive",
                            "source": self.provider, "data_status": "real",
                            "collected_at": datetime.now(timezone.utc).isoformat()})
                except Exception as exc:
                    errors.append(f"{country}/{term}: {str(exc)[:180]}")
                time.sleep(0.35)
        if rows:
            return ConnectorResult(self.provider, "partial" if errors else "success", len(rows), "; ".join(errors[:4]) or "Public Ad Library records retrieved", {}, rows)
        return ConnectorResult(self.provider, "error" if errors else "success", 0,
                               "; ".join(errors[:5]) or "Query completed; no matching ads were returned. This is not proof no ads exist.")
