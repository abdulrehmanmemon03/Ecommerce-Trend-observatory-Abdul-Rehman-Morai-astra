from datetime import datetime, timezone
import time
from .base import BaseConnector, ConnectorResult
from ..config import TRENDS_ENABLED, TRENDS_TIMEFRAME, REQUEST_TIMEOUT

class GoogleTrendsConnector(BaseConnector):
    provider = "google_trends_public_interface"

    def run(self, terms: list[str], countries: list[str]) -> ConnectorResult:
        if not TRENDS_ENABLED:
            return ConnectorResult(self.provider, "unavailable", message="Disabled by TRENDS_ENABLED=false")
        try:
            from pytrends.request import TrendReq
        except ImportError:
            return ConnectorResult(self.provider, "unavailable", message="Install pytrends to enable this connector")
        output = []
        errors = []
        for country in countries:
            for start in range(0, len(terms), 5):
                batch = terms[start:start + 5]
                try:
                    client = TrendReq(hl="en-US", tz=0, timeout=(10, REQUEST_TIMEOUT), retries=1, backoff_factor=0.2)
                    client.build_payload(batch, timeframe=TRENDS_TIMEFRAME, geo=country)
                    frame = client.interest_over_time()
                    if frame is None or frame.empty:
                        continue
                    for term in batch:
                        if term not in frame.columns:
                            continue
                        series = frame[term].dropna()
                        if series.empty:
                            continue
                        current = float(series.iloc[-1])
                        previous = float(series.iloc[:-1].mean()) if len(series) > 1 else current
                        change = ((current - previous) / previous * 100) if previous else 0.0
                        output.append({
                            "country_code": country, "query": term, "search_index": current,
                            "trend_change": round(change, 2), "observed_on": series.index[-1].date().isoformat(),
                            "source": self.provider, "data_status": "real",
                            "source_url": "https://trends.google.com/trends/",
                            "collected_at": datetime.now(timezone.utc).isoformat(),
                            "methodology": "Google Trends normalized relative interest (0-100); not absolute search volume. Public interface accessed via pytrends; unofficial client."
                        })
                except Exception as exc:
                    errors.append(f"{country}/{','.join(batch)}: {str(exc)[:180]}")
                time.sleep(1.0)
        if output:
            status = "partial" if errors else "success"
            return ConnectorResult(self.provider, status, len(output), "; ".join(errors[:4]) or "Fetched normalized interest from Google Trends public interface", {"timeframe": TRENDS_TIMEFRAME, "unofficial_client": True}, output)
        return ConnectorResult(self.provider, "error" if errors else "partial", 0, "; ".join(errors[:5]) or "No trend series returned", {"timeframe": TRENDS_TIMEFRAME})
