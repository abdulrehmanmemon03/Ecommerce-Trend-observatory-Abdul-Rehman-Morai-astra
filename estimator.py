def estimate_sales(search_volume, estimated_units, price, confidence):
    """Return scenario estimates only when a unit-sales proxy was explicitly supplied."""
    if estimated_units is None:
        return {"status":"unavailable","units_low":None,"units_expected":None,"units_high":None,
                "revenue_low":None,"revenue_expected":None,"revenue_high":None,"confidence":None,
                "methodology":"No verified sales or user-supplied unit-demand proxy is available. Search interest alone cannot establish sales."}
    units=max(0,int(estimated_units)); low,expected,high=int(units*.65),units,int(units*1.45)
    p=max(0.0,float(price or 0));
    return {"status":"estimated","units_low":low,"units_expected":expected,"units_high":high,
            "revenue_low":round(low*p,2),"revenue_expected":round(expected*p,2),"revenue_high":round(high*p,2),
            "confidence":round(max(.1,min(.95,float(confidence or .1))),2),
            "methodology":"Scenario range based on explicitly stored unit-demand proxy and price. Not observed competitor sales."}

def opportunity_score(growth, search_volume, ad_status, competitor_count, confidence):
    growth_score=max(0,min(100,50+float(growth or 0)*1.5))
    demand_score=max(0,min(100,(float(search_volume or 0)/10000)*100))
    ad_score=70 if ad_status=="active" else 45 if ad_status=="unknown" else 60
    competition_score=max(0,100-min(100,int(competitor_count or 0)*5))
    confidence_score=max(0,min(100,float(confidence or 0)*100))
    return round(.30*growth_score+.25*demand_score+.15*ad_score+.20*competition_score+.10*confidence_score)
