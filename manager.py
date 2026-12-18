from datetime import datetime, timezone
import json
from .trends import GoogleTrendsConnector
from .google_ads import GoogleAdsKeywordConnector
from .meta_ads import MetaAdLibraryConnector
from .base import ConnectorResult
from ..database import connect
from ..config import PRODUCT_TERMS

COUNTRY_CODES = ["US","CA","GB","DE","FR","IT","ES","NL","AE","SA","IN","PK","JP","AU","BR","MX","ZA","SG","MY","PH"]

class ConnectorManager:
    def __init__(self):
        self.connectors = [GoogleTrendsConnector(), GoogleAdsKeywordConnector(), MetaAdLibraryConnector()]

    def _record_run(self, provider, country, status, started, records, message, details):
        with connect() as db:
            db.execute("INSERT INTO provider_runs(provider,country_code,status,started_at,finished_at,records_written,message,details_json) VALUES(?,?,?,?,?,?,?,?)",
                (provider,country,status,started,datetime.now(timezone.utc).isoformat(),records,message,json.dumps(details)))
            db.execute("INSERT INTO source_status(provider,status,last_attempt_at,last_success_at,last_message,access_mode,updated_at) VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(provider) DO UPDATE SET status=excluded.status,last_attempt_at=excluded.last_attempt_at,last_success_at=COALESCE(excluded.last_success_at,source_status.last_success_at),last_message=excluded.last_message,updated_at=CURRENT_TIMESTAMP",
                (provider,status,started,datetime.now(timezone.utc).isoformat() if status in ("success","partial") else None,message,"public-interface" if provider=="google_trends_public_interface" else "official-api"))

    def _persist_trends(self, data):
        count=0
        with connect() as db:
            for item in data:
                term=item["query"]
                product=db.execute("SELECT id FROM products WHERE lower(name)=lower(?)",(term,)).fetchone()
                if not product:
                    product=db.execute("SELECT id FROM products WHERE lower(name) LIKE ?",(f"%{term.lower()}%",)).fetchone()
                if not product:
                    cur=db.execute("INSERT INTO products(name,category,description) VALUES(?,?,?)",(term.title(),"Trend discovery","Discovered from Google Trends; not independently validated as a product."))
                    product_id=cur.lastrowid
                else: product_id=product[0]
                db.execute("INSERT OR IGNORE INTO market_observations(product_id,country_code,observed_on,search_index,source,confidence,data_status,source_url,collected_at,methodology) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (product_id,item["country_code"],item["observed_on"],item["search_index"],item["source"],0.65,"real",item["source_url"],item["collected_at"],item["methodology"]))
                db.execute("INSERT INTO keywords(product_id,country_code,query,trend_change,source,observed_on,data_status,source_url,collected_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (product_id,item["country_code"],term,item["trend_change"],item["source"],item["observed_on"],"real",item["source_url"],item["collected_at"]))
                count+=1
        return count

    def _persist_google_ads(self, data):
        count=0
        with connect() as db:
            for item in data:
                db.execute("INSERT INTO keywords(country_code,query,monthly_volume,cpc,competition,source,observed_on,data_status,source_url,collected_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (item["country_code"],item["query"],item["monthly_volume"],item["cpc"],item["competition"],item["source"],datetime.now(timezone.utc).date().isoformat(),"real",item["source_url"],item["collected_at"]))
                count+=1
        return count

    def _persist_meta(self, data):
        count=0
        with connect() as db:
            for item in data:
                db.execute("INSERT INTO ads(country_code,platform,advertiser,headline,landing_page,status,first_seen,last_seen,source_url,observed_on,data_status,collected_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (item["country_code"],"Meta",item["advertiser"],item["headline"],item["snapshot_url"],item["status"],item["delivery_start"],item["delivery_stop"] or datetime.now(timezone.utc).date().isoformat(),item["ad_library_url"],datetime.now(timezone.utc).date().isoformat(),"real",item["collected_at"]))
                count+=1
        return count

    def run_all(self, countries=None, terms=None, terms_by_country=None):
        countries=countries or COUNTRY_CODES
        terms=terms or PRODUCT_TERMS
        terms_by_country=terms_by_country or {}
        results=[]
        for connector in self.connectors:
            started=datetime.now(timezone.utc).isoformat()
            if terms_by_country:
                subresults=[]
                for country in countries:
                    local_terms=terms_by_country.get(country, terms)
                    if local_terms:
                        subresults.append(connector.run(local_terms,[country]))
                combined_data=[item for sub in subresults for item in sub.data]
                errors=[sub.message for sub in subresults if sub.message and sub.status in ("error","unavailable","partial")]
                combined_status="success" if subresults and all(x.status=="success" for x in subresults) else ("partial" if combined_data else (subresults[0].status if subresults else "unavailable"))
                result=ConnectorResult(connector.provider,combined_status,len(combined_data),"; ".join(errors[:5]) or "Country-specific query collection completed",{"country_specific_terms":True},combined_data)
            else:
                result=connector.run(terms,countries)
            if connector.provider=="google_trends_public_interface":
                written=self._persist_trends(result.data) if result.data else 0
            elif connector.provider=="google_ads_keyword_planner":
                written=self._persist_google_ads(result.data) if result.data else 0
            else:
                written=self._persist_meta(result.data) if result.data else 0
            self._record_run(result.provider,"",result.status,started,written,result.message,result.details)
            results.append({"provider":result.provider,"status":result.status,"records":written,"message":result.message,"details":result.details})
        return results

    def status(self):
        known=[("google_trends_public_interface","Google Trends (public interface / unofficial client)","public-interface"),
               ("google_ads_keyword_planner","Google Ads Keyword Planner API","official-api"),
               ("meta_ad_library","Meta Ad Library API","official-api"),
               ("tiktok_creative_center","TikTok Creative Center","public-site-no-general-public-product-API")]
        with connect() as db:
            rows={r["provider"]:dict(r) for r in db.execute("SELECT * FROM source_status")}
        output=[]
        for key,label,mode in known:
            row=rows.get(key)
            if row: output.append({**row,"label":label,"access_mode":mode})
            else: output.append({"provider":key,"label":label,"status":"unavailable","last_attempt_at":None,"last_success_at":None,"last_message":"Not run yet or credentials not configured" if key!="tiktok_creative_center" else "No general public product-ad search API is configured; manual research link only.","access_mode":mode})
        return output
