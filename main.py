import io
import csv
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from config import APP_NAME, PRODUCT_TERMS, SEED_DEMO_DATA
from database import connect, init_db
from seed import seed_countries, seed_db
from estimator import estimate_sales, opportunity_score
from manager import ConnectorManager, COUNTRY_CODES

st.set_page_config(page_title=APP_NAME, page_icon="📈", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1500px;}
    [data-testid="stMetric"] {background: linear-gradient(135deg,#14243a,#1b3550); padding: 16px 18px; border: 1px solid #294660; border-radius: 12px;}
    [data-testid="stMetricLabel"] p {color:#b8c9dc !important;}
    [data-testid="stMetricValue"] {color:#f4f8fc !important;}
    .hero {padding: 22px 24px; border-radius: 16px; background: linear-gradient(110deg,#14243a,#24506a); color:white; margin-bottom:18px;}
    .hero p {color:#d5e4f2; margin-bottom:0;}
    .small-note {color:#8190a3;font-size:.86rem;}
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def initialize():
    init_db()
    seed_countries()
    if SEED_DEMO_DATA:
        seed_db()
    return ConnectorManager()

manager = initialize()

def rows(sql, params=()):
    with connect() as db:
        return [dict(r) for r in db.execute(sql, params).fetchall()]

def scalar(sql, params=()):
    with connect() as db:
        result = db.execute(sql, params).fetchone()
        return result[0] if result else 0

def country_options():
    return rows("SELECT code,name,region,currency FROM countries ORDER BY region,name")

def get_products(country, category, query, period):
    where = ["o.data_status!='demo'", "o.observed_on >= date('now', ?)"]
    args = [f"-{period} days"]
    if country != "Worldwide":
        where.append("o.country_code=?"); args.append(country)
    if category != "All categories":
        where.append("p.category=?"); args.append(category)
    if query:
        where.append("(p.name LIKE ? OR p.description LIKE ?)")
        args.extend([f"%{query}%", f"%{query}%"])
    sql = f"""
    SELECT p.id,p.name,p.category,p.description,o.country_code,c.name country,c.currency,
      MAX(o.observed_on) observed_on,AVG(o.search_index) search_index,
      AVG(o.search_volume) search_volume,AVG(o.estimated_units) estimated_units,
      AVG(o.price) price,MAX(o.ad_status) ad_status,MAX(o.competitor_count) competitor_count,
      AVG(o.confidence) confidence,
      (SELECT k.trend_change FROM keywords k WHERE k.product_id=p.id
       AND k.country_code=o.country_code AND k.data_status!='demo'
       ORDER BY k.observed_on DESC LIMIT 1) trend_change,
      MAX(o.source) source,MAX(o.data_status) data_status,
      MAX(o.collected_at) collected_at,MAX(o.methodology) methodology
    FROM products p JOIN market_observations o ON o.product_id=p.id
    JOIN countries c ON c.code=o.country_code
    WHERE {' AND '.join(where)}
    GROUP BY p.id,o.country_code ORDER BY COALESCE(trend_change,0) DESC
    """
    data = rows(sql, args)
    for item in data:
        item["sales_status"] = estimate_sales(item["search_volume"], item["estimated_units"], item["price"], item["confidence"])["status"]
        item["opportunity_score"] = opportunity_score(item["trend_change"], item["search_volume"], item["ad_status"], item["competitor_count"], item["confidence"]) if item["search_index"] is not None else None
    return data

def refresh():
    st.cache_data.clear()
    st.rerun()

# Initialize once per running app process. Streamlit reruns the script on interaction.
countries = country_options()
country_labels = {"Worldwide": "Worldwide"}
country_labels.update({c["code"]: f'{c["name"]} ({c["code"]})' for c in countries})
category_rows = rows("SELECT DISTINCT category FROM products ORDER BY category")
categories = ["All categories"] + [r["category"] for r in category_rows]

with st.sidebar:
    st.markdown("## 🌍 Trend Observatory")
    st.caption("E-commerce market intelligence")
    page = st.radio("Workspace", ["Overview", "Product intelligence", "Keyword research", "Ad library", "Data management"], label_visibility="collapsed")
    st.divider()
    selected_country = st.selectbox("Market", list(country_labels), format_func=lambda x: country_labels[x])
    selected_category = st.selectbox("Category", categories)
    period = st.select_slider("Lookback period", options=[7, 14, 30, 60, 90, 180, 365], value=30, format_func=lambda x: f"{x} days")
    st.divider()
    st.caption("Data integrity")
    st.caption("Real provider data, user-supplied records and demo records are kept distinct.")
    st.caption("Sales are not inferred from search interest.")

st.markdown(f'<div class="hero"><h1 style="margin:0">📈 {APP_NAME}</h1><p>Discover market signals, compare markets and track source-backed e-commerce opportunities.</p></div>', unsafe_allow_html=True)

if page == "Overview":
    products = get_products(selected_country, selected_category, "", period)
    obs_filter = ["data_status!='demo'", "observed_on >= date('now', ?)"]
    args = [f"-{period} days"]
    if selected_country != "Worldwide":
        obs_filter.append("country_code=?"); args.append(selected_country)
    if selected_category != "All categories":
        obs_filter.append("product_id IN (SELECT id FROM products WHERE category=?)"); args.append(selected_category)
    where = " AND ".join(obs_filter)
    product_count = len({p["id"] for p in products})
    growing = sum(1 for p in products if (p["search_index"] or 0) >= 60)
    ads_count = scalar("SELECT COUNT(*) FROM ads WHERE data_status='real'" + (" AND country_code=?" if selected_country != "Worldwide" else ""), (selected_country,) if selected_country != "Worldwide" else ())
    opportunity_count = sum(1 for p in products if (p["opportunity_score"] or 0) >= 65)
    a,b,c,d = st.columns(4)
    a.metric("Products tracked", f"{product_count:,}")
    b.metric("Growing signals", f"{growing:,}")
    c.metric("Verified ads", f"{ads_count:,}")
    d.metric("High opportunity scores", f"{opportunity_count:,}")
    st.caption("Overview excludes demo observations. Search interest is normalized relative interest, not absolute search volume.")
    left,right = st.columns([1.5,1])
    with left:
        st.subheader("Market signals")
        if products:
            chart = pd.DataFrame(products)
            chart = chart.dropna(subset=["search_index"])
            if not chart.empty:
                st.bar_chart(chart.groupby("name", as_index=True)["search_index"].mean().sort_values(ascending=False).head(12))
            st.dataframe(pd.DataFrame(products)[["name","country","category","search_index","trend_change","opportunity_score","data_status"]], use_container_width=True, hide_index=True)
        else:
            st.info("No non-demo observations match these filters yet. Run a provider collection or import your own observations.")
    with right:
        st.subheader("Provider health")
        for provider in manager.status():
            status = provider.get("status", "unavailable")
            icon = "🟢" if status == "success" else "🟡" if status == "partial" else "⚪"
            st.markdown(f"**{icon} {provider['label']}**")
            st.caption(provider.get("last_message") or status)
        st.subheader("Recent collection runs")
        runs = rows("SELECT provider,status,records_written,finished_at,message FROM provider_runs ORDER BY id DESC LIMIT 6")
        if runs:
            st.dataframe(pd.DataFrame(runs), use_container_width=True, hide_index=True)
        else:
            st.caption("No collection runs recorded.")

elif page == "Product intelligence":
    search = st.text_input("Search products", placeholder="e.g. portable blender")
    products = get_products(selected_country, selected_category, search, period)
    st.subheader(f"Product intelligence · {len(products)} results")
    if products:
        frame = pd.DataFrame(products)
        display_cols = ["name","country","category","search_index","trend_change","search_volume","price","ad_status","competitor_count","opportunity_score","sales_status","source","data_status","observed_on"]
        st.dataframe(frame[display_cols], use_container_width=True, hide_index=True)
        selected_id = st.selectbox("Inspect a product", frame["id"].tolist(), format_func=lambda x: f"{frame.loc[frame.id==x,'name'].iloc[0]} · #{x}")
        detail = rows("SELECT * FROM market_observations WHERE product_id=? ORDER BY observed_on DESC", (selected_id,))
        keywords = rows("SELECT * FROM keywords WHERE product_id=? ORDER BY observed_on DESC LIMIT 100", (selected_id,))
        ads = rows("SELECT * FROM ads WHERE product_id=? ORDER BY observed_on DESC LIMIT 100", (selected_id,))
        st.markdown("#### Observation history")
        if detail:
            hist = pd.DataFrame(detail)
            if "search_index" in hist and hist["search_index"].notna().any():
                st.line_chart(hist.sort_values("observed_on").set_index("observed_on")["search_index"])
            st.dataframe(hist, use_container_width=True, hide_index=True)
        x,y = st.columns(2)
        with x:
            st.markdown("#### Related keywords")
            st.dataframe(pd.DataFrame(keywords), use_container_width=True, hide_index=True)
        with y:
            st.markdown("#### Related ads")
            st.dataframe(pd.DataFrame(ads), use_container_width=True, hide_index=True)
    else:
        st.info("No matching product observations. Try a wider period, another market, or run collection.")

elif page == "Keyword research":
    q = st.text_input("Filter keyword", placeholder="Search keyword text")
    sql = "SELECT k.*,p.name product,c.name country FROM keywords k LEFT JOIN products p ON p.id=k.product_id JOIN countries c ON c.code=k.country_code WHERE k.data_status!='demo'"
    params = []
    if selected_country != "Worldwide":
        sql += " AND k.country_code=?"; params.append(selected_country)
    if q:
        sql += " AND k.query LIKE ?"; params.append(f"%{q}%")
    sql += " ORDER BY k.observed_on DESC,k.monthly_volume DESC LIMIT 500"
    data = rows(sql, params)
    st.subheader(f"Keyword observations · {len(data)}")
    if data:
        st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else:
        st.info("No non-demo keyword records found for these filters.")

elif page == "Ad library":
    platform = st.selectbox("Platform", ["All","Meta","Google","TikTok"])
    sql = "SELECT a.*,p.name product,c.name country FROM ads a LEFT JOIN products p ON p.id=a.product_id JOIN countries c ON c.code=a.country_code WHERE a.data_status!='demo'"
    params = []
    if selected_country != "Worldwide":
        sql += " AND a.country_code=?"; params.append(selected_country)
    if platform != "All":
        sql += " AND a.platform=?"; params.append(platform)
    sql += " ORDER BY a.observed_on DESC LIMIT 500"
    data = rows(sql, params)
    st.subheader(f"Ad observations · {len(data)}")
    st.caption("A zero-result public Ad Library query is not proof that no ads are running.")
    if data:
        st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True, column_config={"source_url": st.column_config.LinkColumn("Source"), "landing_page": st.column_config.LinkColumn("Landing page")})
    else:
        st.info("No non-demo ad observations found.")

else:
    st.subheader("Data management")
    st.markdown("#### Run provider collection")
    st.caption("Collection runs synchronously in this Streamlit session. Provider credentials are configured in Streamlit Secrets or environment variables.")
    default_countries = ["US","GB","DE","IT"]
    selected_markets = st.multiselect("Markets to collect", COUNTRY_CODES, default=default_countries)
    terms_text = st.text_area("Product / keyword terms (one per line)", value="\n".join(PRODUCT_TERMS), height=110)
    if st.button("▶ Run collection now", type="primary", disabled=not selected_markets):
        terms = [t.strip() for t in terms_text.splitlines() if t.strip()]
        with st.spinner("Querying configured providers and saving source-attributed results…"):
            try:
                result = manager.run_all(countries=selected_markets, terms=terms or None)
                st.success("Collection finished.")
                st.dataframe(pd.DataFrame(result), use_container_width=True, hide_index=True)
                st.cache_data.clear()
            except Exception as exc:
                st.error(f"Collection failed: {exc}")
    st.divider()
    st.markdown("#### Add a product")
    with st.form("add_product"):
        name = st.text_input("Product name")
        category = st.text_input("Category", value="General")
        description = st.text_area("Description")
        submitted = st.form_submit_button("Save product")
    if submitted:
        if len(name.strip()) < 2:
            st.error("Enter a product name with at least two characters.")
        else:
            with connect() as db:
                db.execute("INSERT INTO products(name,category,description) VALUES(?,?,?)", (name.strip(), category.strip() or "General", description.strip()))
            st.success("Product saved.")
            refresh()
    st.markdown("#### Import observations (CSV)")
    st.caption("Required columns: product_id, country_code, observed_on, estimated_units, price. Imported records are labelled user_supplied.")
    uploaded = st.file_uploader("Upload observation CSV", type=["csv"])
    if uploaded is not None and st.button("Import CSV"):
        try:
            content = uploaded.getvalue().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(content))
            required = {"product_id","country_code","observed_on","estimated_units","price"}
            if not required.issubset(set(reader.fieldnames or [])):
                raise ValueError("CSV is missing required columns: " + ", ".join(sorted(required)))
            imported = 0
            with connect() as db:
                for r in reader:
                    db.execute("""INSERT INTO market_observations
                    (product_id,country_code,observed_on,search_index,search_volume,estimated_units,price,ad_status,competitor_count,source,confidence,data_status,collected_at,methodology)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (int(r["product_id"]),r["country_code"].upper(),r["observed_on"],
                     float(r["search_index"]) if r.get("search_index") else None,
                     int(r["search_volume"]) if r.get("search_volume") else None,
                     int(r["estimated_units"]) if r.get("estimated_units") else None,
                     float(r["price"]) if r.get("price") else None,r.get("ad_status") or "unknown",
                     int(r.get("competitor_count") or 0),r.get("source") or "csv_import",
                     float(r.get("confidence") or .35),"user_supplied",datetime.now(timezone.utc).isoformat(),
                     "Imported CSV; user-supplied, not independently verified"))
                    imported += 1
            st.success(f"Imported {imported} observations.")
            refresh()
        except Exception as exc:
            st.error(f"Import failed: {exc}")
    st.markdown("#### Export product intelligence")
    export_rows = get_products(selected_country, selected_category, "", 365)
    if export_rows:
        export_frame = pd.DataFrame(export_rows)
        st.download_button("⬇ Download products CSV", export_frame.to_csv(index=False).encode("utf-8"), "observatory-products.csv", "text/csv")
    else:
        st.caption("No product data available to export.")
    st.divider()
    st.markdown("#### Provider run history")
    run_rows = rows("SELECT * FROM provider_runs ORDER BY id DESC LIMIT 200")
    if run_rows:
        st.dataframe(pd.DataFrame(run_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No provider runs recorded.")

st.divider()
st.caption("Worldwide E-commerce Trend Observatory · Provider availability depends on credentials, access approval, geography, quotas and provider terms. Real, demo and user-supplied records remain clearly separated.")
