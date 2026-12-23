"""Dashboard numbers are checked against independent SQL on the same database."""
import pandas as pd
import pytest
from sqlalchemy import text

from app.db import engine
from app.services import analytics as A
from app.services.forecast import forecast
from app.services.segmentation import rfm, segment_name


def _sql(query: str, **params) -> float:
    with engine.connect() as conn:
        return conn.execute(text(query), params).scalar()


REV = "SUM(l.quantity * l.unit_price * (1 - l.discount))"
COST = "SUM(l.quantity * l.unit_cost)"
JOIN = "FROM order_lines l JOIN orders o ON o.id = l.order_id JOIN organizations g ON g.id = o.organization_id " \
       "WHERE g.name = 'Nile Home Store (demo)'"


@pytest.fixture(scope="module")
def filters(client, viewer):
    return client.get("/api/analytics/filters", headers=viewer).json()


def test_filters(filters):
    assert filters["regions"] == ["Alexandria", "Canal", "Delta", "Greater Cairo", "Upper Egypt"]
    assert filters["channels"] == ["Marketplace", "Online", "Store"]
    assert filters["date_min"].startswith("2023-01") and filters["date_max"].startswith("2025-12")
    assert filters["currency"] == "EGP"


def test_kpis_match_sql(client, viewer):
    k = client.get("/api/analytics/kpis", headers=viewer,
                   params={"date_from": "2025-01-01", "date_to": "2025-12-31"}).json()
    where = " AND o.order_date BETWEEN :a AND :b"
    revenue = _sql(f"SELECT {REV} {JOIN}{where}", a="2025-01-01", b="2025-12-31")
    cost = _sql(f"SELECT {COST} {JOIN}{where}", a="2025-01-01", b="2025-12-31")
    orders = _sql(f"SELECT COUNT(DISTINCT o.id) {JOIN}{where}", a="2025-01-01", b="2025-12-31")
    assert k["current"]["revenue"] == pytest.approx(revenue, rel=1e-9)
    assert k["current"]["profit"] == pytest.approx(revenue - cost, rel=1e-9)
    assert k["current"]["orders"] == orders
    assert k["current"]["aov"] == pytest.approx(revenue / orders)
    prev = _sql(f"SELECT {REV} {JOIN}{where}", a="2024-01-01", b="2024-12-31")
    assert k["previous"]["revenue"] == pytest.approx(prev, rel=1e-9)
    assert k["change"]["revenue"] == pytest.approx(revenue / prev - 1)
    assert k["period"]["previous_from"] == "2024-01-01"


def test_default_period_is_last_12_months(client, viewer, filters):
    k = client.get("/api/analytics/kpis", headers=viewer).json()
    assert k["period"]["to"] == filters["date_max"]


def test_filters_narrow_results(client, viewer):
    p = {"date_from": "2025-01-01", "date_to": "2025-12-31"}
    total = client.get("/api/analytics/kpis", headers=viewer, params=p).json()["current"]["revenue"]
    cairo = client.get("/api/analytics/kpis", headers=viewer, params={**p, "region": "Greater Cairo"}).json()
    both = client.get("/api/analytics/kpis", headers=viewer,
                      params={**p, "region": ["Greater Cairo", "Alexandria"]}).json()
    assert 0 < cairo["current"]["revenue"] < both["current"]["revenue"] < total
    sql = _sql(f"SELECT {REV} {JOIN} AND o.region = 'Greater Cairo' AND o.order_date BETWEEN :a AND :b",
               a="2025-01-01", b="2025-12-31")
    assert cairo["current"]["revenue"] == pytest.approx(sql, rel=1e-9)


def test_monthly_and_breakdowns_add_up(client, viewer):
    p = {"date_from": "2024-01-01", "date_to": "2024-12-31"}
    total = client.get("/api/analytics/kpis", headers=viewer, params=p).json()["current"]["revenue"]
    months = client.get("/api/analytics/monthly", headers=viewer, params=p).json()
    assert len(months) == 12
    assert sum(m["revenue"] for m in months) == pytest.approx(total)
    for m in months:
        assert m["gross_sales"] - m["discounts"] == pytest.approx(m["revenue"])
        assert m["revenue"] - m["cogs"] == pytest.approx(m["profit"])
    for dim in ("region", "category", "channel", "segment"):
        rows = client.get("/api/analytics/breakdown", headers=viewer, params={**p, "dim": dim}).json()
        assert sum(r["revenue"] for r in rows) == pytest.approx(total)
        assert sum(r["share"] for r in rows) == pytest.approx(1.0, abs=1e-5)
    assert client.get("/api/analytics/breakdown", headers=viewer, params={"dim": "password"}).status_code == 422


def test_yoy(client, viewer):
    y = client.get("/api/analytics/yoy", headers=viewer).json()
    assert y["years"] == [2023, 2024, 2025]
    assert len(y["rows"]) == 12


def test_products_find_the_planted_problems(client, viewer):
    rows = {r["product"]: r for r in client.get("/api/analytics/products", headers=viewer).json()}
    assert len(rows) == 20
    assert rows['Smart TV 50"']["status"] == "Loss-making" and rows['Smart TV 50"']["profit"] < 0
    assert rows["Blender Pro"]["growth"] < 0


def test_customers_and_segments(client, viewer):
    top = client.get("/api/analytics/customers", headers=viewer, params={"n": 5}).json()
    assert len(top) == 5
    assert top[0]["revenue"] >= top[-1]["revenue"]
    seg = client.get("/api/analytics/segments", headers=viewer).json()
    assert sum(s["revenue_share"] for s in seg["summary"]) == pytest.approx(1.0, abs=1e-5)
    assert {"Champions", "At risk"} & {s["segment"] for s in seg["summary"]}


def test_segment_rules():
    assert segment_name(5, 5, 5) == "Champions"
    assert segment_name(1, 1, 1) == "Hibernating"


def test_forecast_endpoint(client, viewer):
    fc = client.get("/api/analytics/forecast", headers=viewer, params={"horizon": 6}).json()
    assert fc["ok"] and "seasonality" in fc["method"]
    assert len(fc["forecast"]) == 6
    assert all(p["low"] <= p["revenue"] <= p["high"] for p in fc["forecast"])
    assert fc["backtest"]["mape"] < 0.25  # honest hold-out error on 3 unseen months


def test_forecast_needs_history():
    lines = pd.DataFrame({"order_date": pd.to_datetime(["2025-01-05", "2025-02-05"]), "revenue": [10.0, 12.0]})
    out = forecast(lines)
    assert not out["ok"] and "at least 6" in out["reason"]


def test_recommendations(client, viewer):
    recs = client.get("/api/analytics/recommendations", headers=viewer).json()
    areas = {r["area"] for r in recs}
    assert "Products" in areas
    assert any("Smart TV" in r["finding"] for r in recs)
    assert all(r["severity"] in {"high", "medium", "info"} for r in recs)


def test_rfm_empty_frame():
    assert rfm(pd.DataFrame()).empty


def test_previous_period():
    ts = pd.Timestamp
    assert A.previous_period(ts("2025-01-01"), ts("2025-12-31")) == (ts("2024-01-01"), ts("2024-12-31"))
    assert A.previous_period(ts("2025-03-01"), ts("2025-03-31")) == (ts("2025-02-01"), ts("2025-02-28"))
    assert A.previous_period(ts("2025-03-10"), ts("2025-03-19")) == (ts("2025-02-28"), ts("2025-03-09"))
