"""Render the README charts from the demo company's data (synthetic) with the app's own services.

Run from backend/:  python scripts/make_readme_images.py
Needs the demo database (start the API once, or set DATABASE_URL) and: pip install plotly kaleido
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db import SessionLocal  # noqa: E402
from app.models import Organization  # noqa: E402
from app.seed import DEMO_ORG  # noqa: E402
from app.services import analytics as A  # noqa: E402
from app.services.forecast import forecast  # noqa: E402
from app.services.segmentation import rfm, segment_summary  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "images"
BLUE, GREEN, ORANGE, RED, PURPLE, SLATE = "#2563eb", "#059669", "#ea580c", "#dc2626", "#7c3aed", "#64748b"
LAYOUT = dict(template="plotly_white", font=dict(family="Inter, Arial", size=13), margin=dict(l=60, r=20, t=60, b=50),
              width=1000, height=460)


def save(fig: go.Figure, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        import plotly
        from kaleido.scopes.plotly import PlotlyScope
        js = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
        png = PlotlyScope(plotlyjs=str(js)).transform(fig.to_plotly_json(), format="png", width=1000, height=460, scale=2)
        (OUT / name).write_bytes(png)
    except ImportError:
        fig.write_image(OUT / name, scale=2)
    print("wrote", OUT / name)


def main() -> None:
    with SessionLocal() as db:
        org = db.query(Organization).filter_by(name=DEMO_ORG).one()
        lines = A.load_lines(db, org.id, apply_dates=False)
    last12 = lines[lines["order_date"] > lines["order_date"].max() - pd.DateOffset(years=1)]

    m = A.monthly(lines)
    fig = go.Figure([go.Bar(x=m["month"], y=m["revenue"], name="Revenue", marker_color=BLUE),
                     go.Scatter(x=m["month"], y=m["profit"], name="Gross profit", line=dict(color=GREEN, width=3))])
    fig.update_layout(title="Monthly revenue and gross profit (EGP), demo company", legend=dict(orientation="h", y=1.08), **LAYOUT)
    save(fig, "monthly_pnl.png")

    p = A.product_performance(last12)
    colors = {"Star": GREEN, "Loss-making": RED, "Declining": ORANGE, "Low margin": PURPLE, "Steady": SLATE}
    fig = go.Figure()
    top = set(p.nlargest(4, "revenue")["product"])
    for status, g in p.groupby("status"):
        labels = [name if (status != "Steady" or name in top) else "" for name in g["product"]]
        fig.add_trace(go.Scatter(x=g["revenue"], y=g["margin"], mode="markers+text", name=status, text=labels,
                                 textposition="top center", marker=dict(size=14, color=colors[status])))
    fig.add_hline(y=0, line_dash="dash", line_color=RED)
    fig.update_layout(title="Products: revenue vs gross margin, last 12 months", xaxis_title="Revenue (EGP)",
                      yaxis_tickformat=".0%", yaxis_title="Gross margin", **LAYOUT)
    save(fig, "products.png")

    fc = forecast(lines)
    hist = fc["history"][-24:]
    f = fc["forecast"]
    fig = go.Figure([
        go.Scatter(x=[h["month"] for h in hist], y=[h["revenue"] for h in hist], name="Actual", line=dict(color=BLUE, width=3)),
        go.Scatter(x=[x["month"] for x in f] + [x["month"] for x in f][::-1],
                   y=[x["high"] for x in f] + [x["low"] for x in f][::-1], fill="toself", fillcolor="rgba(234,88,12,.15)",
                   mode="lines", line=dict(width=0), name="95% interval"),
        go.Scatter(x=[x["month"] for x in f], y=[x["revenue"] for x in f], name="Forecast",
                   line=dict(color=ORANGE, width=3, dash="dash")),
    ])
    fig.update_layout(title=f"6-month revenue forecast (back-test MAPE {fc['backtest']['mape']:.1%})", **LAYOUT)
    save(fig, "forecast.png")

    s = segment_summary(rfm(last12))
    fig = go.Figure(go.Bar(y=s["segment"], x=s["revenue_share"], orientation="h", marker_color=BLUE,
                           text=[f"{v:.0%} · {c} customers" for v, c in zip(s["revenue_share"], s["customers"])],
                           textposition="outside"))
    fig.update_layout(title="Revenue share by RFM customer segment, last 12 months", xaxis_tickformat=".0%",
                      yaxis=dict(autorange="reversed"), **LAYOUT)
    save(fig, "segments.png")


if __name__ == "__main__":
    main()
