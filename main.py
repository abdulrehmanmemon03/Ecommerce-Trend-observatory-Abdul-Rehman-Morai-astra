import csv, io, threading
from datetime import date, datetime, timezone
from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .config import APP_NAME, SEED_DEMO_DATA, SCHEDULER_ENABLED, INGEST_INTERVAL_HOURS
from .database import connect, init_db
from .seed import seed_db, seed_countries
from .estimator import estimate_sales, opportunity_score
from .connectors.manager import ConnectorManager, COUNTRY_CODES

app=FastAPI(title=APP_NAME, version="2.0.0", description="Provider-connected market signals with provenance, timestamps and explicit real/estimated/unavailable labels.")
app.mount("/static",StaticFiles(directory="app/static"),name="static")
manager=ConnectorManager()
_ingest_lock=threading.Lock()
scheduler=None
scheduler_error=None

def run_ingestion(countries=None, terms=None, terms_by_country=None):
    if not _ingest_lock.acquire(blocking=False):
        return [{"status":"skipped","message":"An ingestion run is already in progress"}]
    try:
        return manager.run_all(countries=countries,terms=terms,terms_by_country=terms_by_country)
    finally:
        _ingest_lock.release()

@app.on_event("startup")
def startup():
    global scheduler, scheduler_error
    init_db(); seed_countries()
    if SEED_DEMO_DATA:
        seed_db()
    if SCHEDULER_ENABLED:
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            scheduler=BackgroundScheduler(timezone="UTC")
            scheduler.add_job(run_ingestion,"interval",hours=INGEST_INTERVAL_HOURS,id="provider_ingestion",max_instances=1,coalesce=True)
            scheduler.start()
        except Exception as exc:
            scheduler_error=str(exc)
            print(f"Scheduler unavailable: {exc}")

@app.on_event("shutdown")
def shutdown():
    if scheduler:
        scheduler.shutdown(wait=False)

@app.get("/",response_class=HTMLResponse)
def home():
    with open("app/static/index.html",encoding="utf-8") as f: return f.read()

@app.get("/api/health")
def health():
    with connect() as db:
        count=db.execute("SELECT COUNT(*) FROM market_observations WHERE data_status!='demo'").fetchone()[0]
    return {"status":"ok","database":"connected","version":"2.0.0","verified_observations":count,"demo_seed_enabled":SEED_DEMO_DATA,"scheduler_configured":SCHEDULER_ENABLED,"scheduler_running":scheduler is not None,"scheduler_error":scheduler_error}

@app.get("/api/countries")
def countries():
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM countries ORDER BY region,name")]

@app.get("/api/categories")
def categories():
    with connect() as db: return [r[0] for r in db.execute("SELECT DISTINCT category FROM products ORDER BY category")]

@app.get("/api/providers/status")
def provider_status():
    return {"providers":manager.status(),"scheduler":{"configured":SCHEDULER_ENABLED,"running":scheduler is not None,"interval_hours":INGEST_INTERVAL_HOURS,"error":scheduler_error},"disclaimer":"Provider availability depends on credentials, access approval, geography, quotas and provider terms."}

@app.get("/api/providers/runs")
def provider_runs(limit:int=Query(50,ge=1,le=200)):
    with connect() as db: return [dict(r) for r in db.execute("SELECT * FROM provider_runs ORDER BY id DESC LIMIT ?",(limit,))]

class IngestionRequest(BaseModel):
    countries:list[str]=Field(default_factory=list)
    terms:list[str]=Field(default_factory=list)
    terms_by_country:dict[str,list[str]]=Field(default_factory=dict)

@app.post("/api/providers/run",status_code=202)
def trigger_ingestion(item:IngestionRequest,background_tasks:BackgroundTasks):
    countries_list=list(dict.fromkeys([c.upper() for c in item.countries if len(c)==2])) or (list(dict.fromkeys(k.upper() for k in item.terms_by_country)) if item.terms_by_country else COUNTRY_CODES)
    if any(c not in COUNTRY_CODES and c not in {"PK","ZA","MY","PH"} for c in countries_list):
        raise HTTPException(400,"One or more country codes are not supported by this installation")
    terms=[t.strip() for t in item.terms if t.strip()] or None
    terms_by_country={k.upper():[t.strip() for t in v if t.strip()] for k,v in item.terms_by_country.items()}
    if any(k not in countries_list for k in terms_by_country): raise HTTPException(400,"terms_by_country keys must be included in countries")
    background_tasks.add_task(run_ingestion,countries_list,terms,terms_by_country or None)
    return {"status":"queued","countries":countries_list,"terms":terms or "configured product terms","country_specific_terms":bool(terms_by_country),"message":"Ingestion queued. Check /api/providers/runs and /api/providers/status for results."}

@app.get("/api/overview")
def overview(country:str="Worldwide",category:str="All categories",period:int=30):
    where=["o.data_status!='demo'"]; args=[]
    if country!="Worldwide": where.append("o.country_code=?"); args.append(country)
    if category!="All categories": where.append("p.category=?"); args.append(category)
    where.append("o.observed_on >= date('now', ?)"); args.append(f"-{max(1,min(period,365))} days")
    clause=" WHERE "+" AND ".join(where)
    with connect() as db:
        row=db.execute(f"""SELECT COUNT(DISTINCT p.id) products,
          SUM(CASE WHEN o.search_index >= 60 THEN 1 ELSE 0 END) growing,
          AVG(o.confidence) avg_confidence FROM market_observations o JOIN products p ON p.id=o.product_id {clause}""",args).fetchone()
        ads_args=[]; ads_where=["a.data_status='real'"]
        if country!="Worldwide": ads_where.append("a.country_code=?"); ads_args.append(country)
        ads=db.execute("SELECT COUNT(*) FROM ads a WHERE "+" AND ".join(ads_where),ads_args).fetchone()[0]
        opp=db.execute(f"SELECT COUNT(*) FROM (SELECT p.id, MAX(o.search_index) idx FROM market_observations o JOIN products p ON p.id=o.product_id {clause} GROUP BY p.id) WHERE idx>=65",args).fetchone()[0]
    return {"products_tracked":row["products"] or 0,"growing_signals":row["growing"] or 0,"ads_found":ads,"opportunities":opp,"average_confidence":round(row["avg_confidence"] or 0,2),"data_note":"Only non-demo observations are counted. Search interest is normalized, not absolute search volume. Sales are unavailable unless supported by a separate sales dataset."}

@app.get("/api/products")
def products(country:str="Worldwide",category:str="All categories",q:str="",period:int=30):
    clauses=["o.data_status!='demo'"]; args=[]
    if country!="Worldwide": clauses.append("o.country_code=?"); args.append(country)
    if category!="All categories": clauses.append("p.category=?"); args.append(category)
    if q: clauses.append("(p.name LIKE ? OR p.description LIKE ?)"); args.extend([f"%{q}%",f"%{q}%"])
    clauses.append("o.observed_on >= date('now', ?)"); args.append(f"-{max(1,min(period,365))} days")
    sql=f"""SELECT p.id,p.name,p.category,p.description,o.country_code,c.name country,c.currency,
      MAX(o.observed_on) observed_on,AVG(o.search_index) search_index,AVG(o.search_volume) search_volume,
      AVG(o.estimated_units) estimated_units,AVG(o.price) price,
      MAX(o.ad_status) ad_status,MAX(o.competitor_count) competitor_count,AVG(o.confidence) confidence,
      (SELECT k.trend_change FROM keywords k WHERE k.product_id=p.id AND k.country_code=o.country_code AND k.data_status!='demo' ORDER BY k.observed_on DESC LIMIT 1) trend_change,
      MAX(o.source) source,MAX(o.data_status) data_status,MAX(o.collected_at) collected_at,MAX(o.methodology) methodology
      FROM products p JOIN market_observations o ON o.product_id=p.id JOIN countries c ON c.code=o.country_code
      WHERE {' AND '.join(clauses)} GROUP BY p.id,o.country_code ORDER BY COALESCE(trend_change,0) DESC"""
    with connect() as db: rows=[dict(r) for r in db.execute(sql,args)]
    for r in rows:
        r["sales_estimate"]=estimate_sales(r["search_volume"],r["estimated_units"],r["price"],r["confidence"])
        r["opportunity_score"]=opportunity_score(r["trend_change"],r["search_volume"],r["ad_status"],r["competitor_count"],r["confidence"]) if r["search_index"] is not None else None
    return rows

@app.get("/api/trends/history")
def trends_history(country:str="Worldwide",period:int=90):
    sql="SELECT o.observed_on day,AVG(o.search_index) value,COUNT(*) observations FROM market_observations o WHERE o.data_status='real' AND o.search_index IS NOT NULL AND o.observed_on>=date('now', ?)"
    args=[f"-{max(1,min(period,365))} days"]
    if country!="Worldwide": sql+=" AND o.country_code=?"; args.append(country)
    sql+=" GROUP BY o.observed_on ORDER BY o.observed_on"
    with connect() as db: return [dict(r) for r in db.execute(sql,args)]

@app.get("/api/products/{product_id}")
def product_detail(product_id:int,country:str="Worldwide"):
    with connect() as db:
        p=db.execute("SELECT * FROM products WHERE id=?",(product_id,)).fetchone()
        if not p: raise HTTPException(404,"Product not found")
        sql="SELECT o.*,c.name country,c.currency FROM market_observations o JOIN countries c ON c.code=o.country_code WHERE product_id=?"; args=[product_id]
        if country!="Worldwide": sql+=" AND country_code=?"; args.append(country)
        sql+=" ORDER BY observed_on DESC"; obs=[dict(r) for r in db.execute(sql,args)]
        kws=[dict(r) for r in db.execute("SELECT * FROM keywords WHERE product_id=? ORDER BY observed_on DESC",(product_id,))]
        ads=[dict(r) for r in db.execute("SELECT * FROM ads WHERE product_id=? ORDER BY observed_on DESC",(product_id,))]
    return {"product":dict(p),"observations":obs,"keywords":kws,"ads":ads}

@app.get("/api/keywords")
def keywords(country:str="Worldwide",q:str=""):
    sql="SELECT k.*,p.name product,c.name country FROM keywords k LEFT JOIN products p ON p.id=k.product_id JOIN countries c ON c.code=k.country_code WHERE k.data_status!='demo'"; args=[]
    if country!="Worldwide": sql+=" AND k.country_code=?"; args.append(country)
    if q: sql+=" AND k.query LIKE ?"; args.append(f"%{q}%")
    sql+=" ORDER BY k.observed_on DESC,k.monthly_volume DESC LIMIT 500"
    with connect() as db: return [dict(r) for r in db.execute(sql,args)]

@app.get("/api/ads")
def ads(country:str="Worldwide",platform:str="All"):
    sql="SELECT a.*,p.name product,c.name country FROM ads a LEFT JOIN products p ON p.id=a.product_id JOIN countries c ON c.code=a.country_code WHERE a.data_status!='demo'"; args=[]
    if country!="Worldwide": sql+=" AND a.country_code=?"; args.append(country)
    if platform!="All": sql+=" AND a.platform=?"; args.append(platform)
    sql+=" ORDER BY a.observed_on DESC LIMIT 500"
    with connect() as db: return [dict(r) for r in db.execute(sql,args)]

class ProductIn(BaseModel):
    name:str=Field(min_length=2,max_length=160); category:str=Field(min_length=2,max_length=100); description:str=""
class ObservationIn(BaseModel):
    product_id:int; country_code:str; observed_on:str=date.today().isoformat(); search_index:float|None=None
    search_volume:int|None=None; estimated_units:int|None=None; price:float|None=None
    ad_status:str="unknown"; competitor_count:int=0; source:str="manual"; confidence:float=.35
class KeywordIn(BaseModel):
    product_id:int|None=None; country_code:str; query:str; monthly_volume:int|None=None
    cpc:float|None=None; competition:str="unknown"; trend_change:float=0; source:str="manual"
class AdIn(BaseModel):
    product_id:int|None=None; country_code:str; platform:str; advertiser:str=""; headline:str=""
    landing_page:str=""; status:str="not_checked"; first_seen:str|None=None; last_seen:str|None=None; source_url:str=""

@app.post("/api/products",status_code=201)
def create_product(item:ProductIn):
    with connect() as db:
        cur=db.execute("INSERT INTO products(name,category,description) VALUES(?,?,?)",(item.name,item.category,item.description))
        return {"id":cur.lastrowid,**item.model_dump()}

@app.post("/api/observations",status_code=201)
def add_observation(item:ObservationIn):
    with connect() as db:
        try:
            cur=db.execute("INSERT INTO market_observations(product_id,country_code,observed_on,search_index,search_volume,estimated_units,price,ad_status,competitor_count,source,confidence,data_status,collected_at,methodology) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (*item.model_dump().values(),"user_supplied",datetime.now(timezone.utc).isoformat(),"User-supplied record; not independently verified"))
        except Exception as e: raise HTTPException(400,str(e))
        return {"id":cur.lastrowid,"status":"created","data_status":"user_supplied"}

@app.post("/api/keywords",status_code=201)
def add_keyword(item:KeywordIn):
    with connect() as db:
        cur=db.execute("INSERT INTO keywords(product_id,country_code,query,monthly_volume,cpc,competition,trend_change,source,data_status,collected_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(*item.model_dump().values(),"user_supplied",datetime.now(timezone.utc).isoformat()))
        return {"id":cur.lastrowid,"status":"created"}

@app.post("/api/ads",status_code=201)
def add_ad(item:AdIn):
    with connect() as db:
        cur=db.execute("INSERT INTO ads(product_id,country_code,platform,advertiser,headline,landing_page,status,first_seen,last_seen,source_url,data_status,collected_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(*item.model_dump().values(),"user_supplied",datetime.now(timezone.utc).isoformat()))
        return {"id":cur.lastrowid,"status":"created"}

@app.get("/api/export/products.csv")
def export_products(country:str="Worldwide",category:str="All categories"):
    rows=products(country,category)
    out=io.StringIO(); fields=["name","category","country","search_index","search_volume","trend_change","estimated_units","price","ad_status","competitor_count","opportunity_score","source","data_status","collected_at"]
    writer=csv.DictWriter(out,fieldnames=fields,extrasaction="ignore"); writer.writeheader(); writer.writerows(rows)
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=observatory-products.csv"})

@app.post("/api/import/observations")
async def import_observations(file:UploadFile=File(...)):
    if not file.filename.lower().endswith(".csv"): raise HTTPException(400,"Upload a CSV file")
    raw=(await file.read()).decode("utf-8-sig"); reader=csv.DictReader(io.StringIO(raw))
    required={"product_id","country_code","observed_on","estimated_units","price"}
    if not required.issubset(set(reader.fieldnames or [])): raise HTTPException(400,f"CSV must include: {', '.join(sorted(required))}")
    count=0
    with connect() as db:
        for r in reader:
            db.execute("INSERT INTO market_observations(product_id,country_code,observed_on,search_index,search_volume,estimated_units,price,ad_status,competitor_count,source,confidence,data_status,collected_at,methodology) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [int(r["product_id"]),r["country_code"],r["observed_on"],float(r["search_index"]) if r.get("search_index") else None,int(r["search_volume"]) if r.get("search_volume") else None,int(r["estimated_units"]) if r.get("estimated_units") else None,float(r["price"]) if r.get("price") else None,r.get("ad_status") or "unknown",int(r.get("competitor_count") or 0),r.get("source") or "csv_import",float(r.get("confidence") or .35),"user_supplied",datetime.now(timezone.utc).isoformat(),"Imported CSV; user-supplied, not independently verified"])
            count+=1
    return {"imported":count,"data_status":"user_supplied"}
