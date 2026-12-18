from datetime import date, timedelta
import random
from .database import connect

COUNTRIES = [
 ("US","United States","USD","en","North America"),("CA","Canada","CAD","en","North America"),
 ("GB","United Kingdom","GBP","en","Europe"),("DE","Germany","EUR","de","Europe"),
 ("FR","France","EUR","fr","Europe"),("IT","Italy","EUR","it","Europe"),
 ("ES","Spain","EUR","es","Europe"),("NL","Netherlands","EUR","nl","Europe"),
 ("AE","United Arab Emirates","AED","ar","Middle East"),("SA","Saudi Arabia","SAR","ar","Middle East"),
 ("IN","India","INR","hi","Asia"),("PK","Pakistan","PKR","ur","Asia"),
 ("JP","Japan","JPY","ja","Asia"),("AU","Australia","AUD","en","Oceania"),
 ("BR","Brazil","BRL","pt","South America"),("MX","Mexico","MXN","es","North America"),
 ("ZA","South Africa","ZAR","en","Africa"),("SG","Singapore","SGD","en","Asia"),
 ("MY","Malaysia","MYR","ms","Asia"),("PH","Philippines","PHP","en","Asia")]
PRODUCTS = [
 ("Portable Blender","Home & Kitchen","Rechargeable personal blender"),
 ("LED Skincare Mask","Beauty & Personal Care","At-home LED facial care device"),
 ("Pet Water Fountain","Pet Products","Filtered automatic drinking fountain"),
 ("Mini Thermal Printer","Electronics","Pocket-sized wireless thermal printer"),
 ("Smart Ring","Electronics","Compact wearable activity tracker"),
 ("Resistance Bands Set","Fitness & Health","Portable resistance training kit"),
 ("Air Fryer Accessories","Home & Kitchen","Reusable cooking accessories"),
 ("Travel Compression Cubes","Travel","Space-saving luggage organizers"),
 ("Solar Garden Lights","Home & Garden","Outdoor solar-powered lighting"),
 ("Reusable Water Bottle","Sports & Outdoors","Insulated reusable bottle")]

def seed_countries():
    with connect() as db:
        db.executemany("INSERT OR IGNORE INTO countries VALUES (?,?,?,?,?)", COUNTRIES)

def seed_db():
    random.seed(23)
    with connect() as db:
        db.executemany("INSERT OR IGNORE INTO countries VALUES (?,?,?,?,?)", COUNTRIES)
        if db.execute("SELECT COUNT(*) FROM products").fetchone()[0]: return
        ids=[]
        for p in PRODUCTS:
            cur=db.execute("INSERT INTO products(name,category,description) VALUES(?,?,?)",p); ids.append(cur.lastrowid)
        today=date.today()
        for pi,pid in enumerate(ids):
            for ci,(code,*_) in enumerate(COUNTRIES):
                base=random.randint(20,85)
                growth=random.uniform(-12,55) if pi != 2 else random.uniform(-8,24)
                units=random.randint(120,2600)
                price=round(random.uniform(14,95),2)
                status=random.choices(["active","not_found","unknown"],[.52,.32,.16])[0]
                for day in range(0,90,7):
                    d=today-timedelta(days=day)
                    idx=max(5,min(100,base*(1+growth/100*(90-day)/90)+random.uniform(-5,5)))
                    db.execute("""INSERT OR IGNORE INTO market_observations
                    (product_id,country_code,observed_on,search_index,search_volume,estimated_units,price,ad_status,competitor_count,source,confidence)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(pid,code,d.isoformat(),round(idx,1),int(idx*random.randint(80,190)),int(units*(.85+(90-day)/300)),price,status,random.randint(1,18),"demo",round(random.uniform(.35,.68),2)))
                db.execute("INSERT INTO keywords(product_id,country_code,query,monthly_volume,cpc,competition,trend_change,source) VALUES(?,?,?,?,?,?,?,?)",
                  (pid,code,pid and PRODUCTS[pi][0].lower(),int(base*random.randint(150,650)),round(random.uniform(.2,2.8),2),random.choice(["low","medium","high"]),round(growth,1),"demo"))
                if status=="active":
                    db.execute("INSERT INTO ads(product_id,country_code,platform,advertiser,headline,status,first_seen,last_seen,source_url) VALUES(?,?,?,?,?,?,?,?,?)",
                      (pid,code,random.choice(["Meta","Google","TikTok"]),"Example advertiser",f"Discover {PRODUCTS[pi][0]}","active",(today-timedelta(days=random.randint(5,60))).isoformat(),today.isoformat(),"https://www.facebook.com/ads/library/"))
        db.execute("UPDATE market_observations SET data_status='demo' WHERE source='demo'")
        db.execute("UPDATE keywords SET data_status='demo' WHERE source='demo'")
        db.execute("UPDATE ads SET data_status='demo' WHERE advertiser='Example advertiser'")
