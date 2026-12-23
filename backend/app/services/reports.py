"""Excel export of the dashboard numbers."""
from __future__ import annotations

import io

import pandas as pd

from . import analytics as A
from .forecast import forecast
from .segmentation import rfm, segment_summary


def excel_report(lines: pd.DataFrame, kpi: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        rows = [{"metric": k, "current": kpi["current"].get(k), "previous": kpi["previous"].get(k),
                 "change": kpi["change"].get(k)} for k in kpi["current"]]
        pd.DataFrame(rows).to_excel(xw, sheet_name="kpis", index=False)
        A.monthly(lines).assign(month=lambda d: d["month"].dt.strftime("%Y-%m")).to_excel(xw, sheet_name="monthly_pnl", index=False)
        for dim in ("region", "category", "channel"):
            A.by_dimension(lines, dim).to_excel(xw, sheet_name=f"by_{dim}", index=False)
        A.product_performance(lines).to_excel(xw, sheet_name="products", index=False)
        seg = rfm(lines)
        segment_summary(seg).to_excel(xw, sheet_name="segments", index=False)
        seg.assign(last_order=seg["last_order"].dt.date if not seg.empty else None).to_excel(xw, sheet_name="customers_rfm", index=False)
        fc = forecast(lines)
        if fc.get("ok"):
            pd.DataFrame(fc["forecast"]).to_excel(xw, sheet_name="forecast", index=False)
    return buf.getvalue()
