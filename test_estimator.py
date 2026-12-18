from estimator import estimate_sales, opportunity_score


def test_sales_scenarios_are_ordered_when_proxy_exists():
    result = estimate_sales(1200, 100, 20, .5)
    assert result["status"] == "estimated"
    assert result["units_low"] <= result["units_expected"] <= result["units_high"]
    assert result["revenue_low"] <= result["revenue_expected"] <= result["revenue_high"]
    assert result["confidence"] == .5


def test_sales_are_unavailable_without_sales_proxy():
    result = estimate_sales(1200, None, None, None)
    assert result["status"] == "unavailable"
    assert result["units_expected"] is None
    assert result["revenue_expected"] is None


def test_opportunity_score_is_bounded():
    assert 0 <= opportunity_score(100, 100000, "active", 0, 1) <= 100
    assert 0 <= opportunity_score(-100, 0, "unknown", 100, 0) <= 100
