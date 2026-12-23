"""Plain-language recommendations built from the numbers.

Each rule checks a condition on the computed tables and, when it holds,
returns a finding with the figures behind it and a suggested action. No
recommendation is produced without data to support it.
"""
from __future__ import annotations

import pandas as pd

from . import analytics as A
from .segmentation import rfm, segment_summary


def _money(x: float, cur: str) -> str:
    return f"{x:,.0f} {cur}"


def recommendations(lines: pd.DataFrame, k: dict, currency: str = "EGP") -> list[dict]:
    out: list[dict] = []
    if lines.empty:
        return out
    ch = k.get("change", {})

    if ch.get("revenue") is not None and ch["revenue"] <= -0.05:
        out.append({"severity": "high", "area": "Revenue",
                    "finding": f"Revenue is down {abs(ch['revenue']):.0%} vs the previous period "
                               f"({_money(k['current']['revenue'], currency)} vs {_money(k['previous']['revenue'], currency)}).",
                    "action": "Check which region and category drive the drop in the breakdowns below."})
    elif ch.get("revenue") is not None and ch["revenue"] >= 0.1:
        out.append({"severity": "info", "area": "Revenue",
                    "finding": f"Revenue grew {ch['revenue']:.0%} vs the previous period.",
                    "action": "Make sure stock and staffing keep up with the higher demand."})
    if ch.get("margin") is not None and ch["margin"] <= -0.02:
        out.append({"severity": "high", "area": "Profitability",
                    "finding": f"Gross margin fell {abs(ch['margin']) * 100:.1f} points to {k['current']['margin']:.1%}.",
                    "action": "Review discounts and supplier costs on the lowest-margin products."})

    prods = A.product_performance(lines)
    loss = prods[prods["status"] == "Loss-making"]
    if not loss.empty:
        names = ", ".join(loss["product"].head(3))
        out.append({"severity": "high", "area": "Products",
                    "finding": f"{len(loss)} product(s) sell below cost after discounts: {names} "
                               f"(total loss {_money(-loss['profit'].sum(), currency)}).",
                    "action": "Raise the price or cap the discount on these items."})
    declining = prods[prods["status"] == "Declining"]
    if not declining.empty:
        r = declining.sort_values("growth").iloc[0]
        out.append({"severity": "medium", "area": "Products",
                    "finding": f"{r['product']} sales fell {abs(r['growth']):.0%} in the last 90 days vs the 90 before.",
                    "action": "Check stock-outs, pricing and competitor offers for this product."})
    stars = prods[prods["status"] == "Star"]
    if not stars.empty:
        out.append({"severity": "info", "area": "Products",
                    "finding": f"Stars (high revenue and above-median margin): {', '.join(stars['product'].head(3))}.",
                    "action": "Keep these in stock and feature them in marketing."})

    disc = lines.assign(discounted=lines["discount"] > 0).groupby("discounted").apply(
        lambda d: d["profit"].sum() / d["revenue"].sum() if d["revenue"].sum() else 0, include_groups=False)
    if True in disc.index and False in disc.index and disc[False] - disc[True] > 0.05:
        share = (lines["discount"] > 0).mean()
        out.append({"severity": "medium", "area": "Pricing",
                    "finding": f"Discounted lines ({share:.0%} of lines) earn a {disc[True]:.1%} margin vs "
                               f"{disc[False]:.1%} at full price.",
                    "action": "Test smaller discounts; target them at at-risk customers instead of everyone."})

    regions = A.by_dimension(lines, "region")
    if len(regions) >= 2:
        low = regions.sort_values("margin").iloc[0]
        if low["margin"] < regions["margin"].median() - 0.05:
            out.append({"severity": "medium", "area": "Regions",
                        "finding": f"{low['region']} has the lowest margin ({low['margin']:.1%}).",
                        "action": "Compare delivery costs and discounting in this region."})

    seg = segment_summary(rfm(lines))
    risk = seg[seg["segment"].isin(["At risk", "Can't lose them"])]
    if not risk.empty and risk["revenue"].sum() > 0:
        out.append({"severity": "high" if risk["revenue_share"].sum() > 0.15 else "medium", "area": "Customers",
                    "finding": f"{int(risk['customers'].sum())} valuable customers have gone quiet; they brought "
                               f"{risk['revenue_share'].sum():.0%} of revenue.",
                    "action": "Start a win-back campaign this week (personal message plus a time-limited offer)."})
    order = {"high": 0, "medium": 1, "info": 2}
    return sorted(out, key=lambda r: order[r["severity"]])
