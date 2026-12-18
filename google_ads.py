from datetime import datetime, timezone
import time

import requests

from base import BaseConnector, ConnectorResult
from config import (
    GOOGLE_ADS_CLIENT_ID,
    GOOGLE_ADS_CLIENT_SECRET,
    GOOGLE_ADS_REFRESH_TOKEN,
    GOOGLE_ADS_CUSTOMER_ID,
    GOOGLE_ADS_LOGIN_CUSTOMER_ID,
    GOOGLE_ADS_API_VERSION,
    REQUEST_TIMEOUT,
)

GEO_TARGETS = {
    "US": "2840", "GB": "2826", "DE": "2276", "FR": "2250", "IT": "2380",
    "ES": "2724", "NL": "2528", "CA": "2124", "AU": "2036", "IN": "2356",
    "AE": "2784", "SA": "2682", "BR": "2076", "JP": "2392", "SG": "2702",
    "MX": "2484", "PL": "2616", "SE": "2752", "CH": "2756", "IE": "2372",
}


class GoogleAdsKeywordConnector(BaseConnector):
    provider = "google_ads_keyword_planner"

    def run(self, terms: list[str], countries: list[str]) -> ConnectorResult:
        required = [
            GOOGLE_ADS_CLIENT_ID,
            GOOGLE_ADS_CLIENT_SECRET,
            GOOGLE_ADS_REFRESH_TOKEN,
            GOOGLE_ADS_CUSTOMER_ID,
        ]
        if not all(required):
            return ConnectorResult(
                self.provider,
                "unavailable",
                message=(
                    "Requires Google Ads OAuth client ID/secret, refresh token "
                    "and customer ID. Google Ads API access must be enabled for "
                    "the Google Cloud project."
                ),
            )

        try:
            token_response = requests.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": GOOGLE_ADS_CLIENT_ID,
                    "client_secret": GOOGLE_ADS_CLIENT_SECRET,
                    "refresh_token": GOOGLE_ADS_REFRESH_TOKEN,
                    "grant_type": "refresh_token",
                },
                timeout=REQUEST_TIMEOUT,
            )
            token_response.raise_for_status()
            access_token = token_response.json()["access_token"]
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }
            if GOOGLE_ADS_LOGIN_CUSTOMER_ID:
                headers["login-customer-id"] = GOOGLE_ADS_LOGIN_CUSTOMER_ID
        except Exception as exc:
            return ConnectorResult(
                self.provider, "error", message=f"OAuth failed: {str(exc)[:220]}"
            )

        records, errors = [], []
        for country in countries:
            geo = GEO_TARGETS.get(country)
            if not geo:
                continue
            url = (
                f"https://googleads.googleapis.com/{GOOGLE_ADS_API_VERSION}/"
                f"customers/{GOOGLE_ADS_CUSTOMER_ID}:generateKeywordHistoricalMetrics"
            )
            body = {
                "keywords": terms[:100],
                "geoTargetConstants": [f"geoTargetConstants/{geo}"],
                "keywordPlanNetwork": "GOOGLE_SEARCH",
                "language": "languageConstants/1000",
            }
            try:
                response = requests.post(
                    url, headers=headers, json=body, timeout=REQUEST_TIMEOUT
                )
                response.raise_for_status()
                for item in response.json().get("results", []):
                    metrics = item.get("keywordMetrics", {})
                    cpc_micros = metrics.get("averageCpcMicros")
                    records.append({
                        "country_code": country,
                        "query": item.get("text", ""),
                        "monthly_volume": metrics.get("avgMonthlySearches"),
                        "cpc": (
                            float(cpc_micros) / 1_000_000
                            if cpc_micros is not None else None
                        ),
                        "competition": str(
                            metrics.get("competition", "UNSPECIFIED")
                        ).lower(),
                        "source": self.provider,
                        "data_status": "real",
                        "source_url": "https://ads.google.com/home/tools/keyword-planner/",
                        "collected_at": datetime.now(timezone.utc).isoformat(),
                    })
            except Exception as exc:
                errors.append(f"{country}: {str(exc)[:180]}")
            time.sleep(0.25)

        if records:
            return ConnectorResult(
                self.provider,
                "partial" if errors else "success",
                len(records),
                "; ".join(errors[:4]) or "Keyword metrics retrieved",
                {"api_version": GOOGLE_ADS_API_VERSION},
                records,
            )
        return ConnectorResult(
            self.provider,
            "error" if errors else "unavailable",
            0,
            "; ".join(errors[:5]) or "No supported country target or results",
        )
