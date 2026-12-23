import io

import pandas as pd
from openpyxl import load_workbook

GOOD = """order_id,order_date,customer_id,customer_name,region,channel,sku,product_name,category,quantity,unit_price,unit_cost,discount
SO-1,2025-01-15,C-1,Ahmed,Cairo,Online,SKU-1,Air Fryer,Kitchen,2,3200,2300,0.1
SO-1,2025-01-15,C-1,Ahmed,Cairo,Online,SKU-2,Kettle,Kitchen,1,600,400,0
SO-2,2025-02-03,C-2,Mona,Giza,Store,SKU-1,Air Fryer,Kitchen,1,3200,2300,10
SO-3,not-a-date,C-2,Mona,Giza,Store,SKU-1,Air Fryer,Kitchen,1,3200,2300,0
SO-4,2025-02-10,C-3,Omar,Giza,Store,SKU-2,Kettle,Kitchen,-1,600,400,0
"""


def test_template_download(client, viewer):
    r = client.get("/api/data/template", headers=viewer)
    assert r.status_code == 200
    df = pd.read_csv(io.StringIO(r.text))
    assert {"order_id", "order_date", "sku", "unit_cost"} <= set(df.columns)


def test_upload_import_and_dedup(client, other_company):
    # warm the analytics cache with the empty state; the import must invalidate it
    assert client.get("/api/analytics/kpis", headers=other_company).json() == {"empty": True}
    files = {"file": ("sales.csv", GOOD.encode(), "text/csv")}
    r = client.post("/api/data/upload", headers=other_company, files=files)
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["orders_added"] == 2 and rep["lines_added"] == 3 and rep["error_count"] == 2
    assert any("invalid order_date" in e for e in rep["errors"])
    assert any("quantity" in e for e in rep["errors"])
    k = client.get("/api/analytics/kpis", headers=other_company,
                   params={"date_from": "2025-01-01", "date_to": "2025-12-31"}).json()
    # 2*3200*0.9 + 600 + 3200*0.9 ("10" in the file means 10%)
    assert k["current"]["revenue"] == 5760 + 600 + 2880
    assert k["current"]["orders"] == 2 and k["current"]["customers"] == 2
    again = client.post("/api/data/upload", headers=other_company, files=files).json()
    assert again["orders_added"] == 0 and again["orders_skipped_existing"] == 2


def test_upload_rejects_bad_files(client, other_company):
    r = client.post("/api/data/upload", headers=other_company,
                    files={"file": ("sales.csv", b"order_id,amount\n1,5\n", "text/csv")})
    assert r.status_code == 422 and "Missing columns" in r.json()["detail"]
    r = client.post("/api/data/upload", headers=other_company, files={"file": ("notes.txt", b"hi", "text/plain")})
    assert r.status_code == 400


def test_excel_export(client, analyst):
    r = client.get("/api/data/export", headers=analyst, params={"date_from": "2025-01-01", "date_to": "2025-12-31"})
    assert r.status_code == 200
    assert "business_report_2025-01-01_2025-12-31.xlsx" in r.headers["content-disposition"]
    wb = load_workbook(io.BytesIO(r.content), read_only=True)
    assert {"kpis", "monthly_pnl", "by_region", "products", "segments", "forecast"} <= set(wb.sheetnames)
