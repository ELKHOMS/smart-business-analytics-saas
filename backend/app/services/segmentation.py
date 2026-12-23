"""Customer segmentation with RFM (Recency, Frequency, Monetary).

Each customer gets a 1-5 score for each dimension from quintiles of the
organization's own customers (5 = best: most recent, most frequent, highest
spend). The scores map to named segments with a clear business action.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENTS = {  # name: (rule, suggested action)
    "Champions": "Reward them: early access, referral programme",
    "Loyal": "Upsell higher-value products; ask for reviews",
    "Potential loyalists": "Offer a membership or bundle to build the habit",
    "New customers": "Onboard well: welcome offer on the second purchase",
    "At risk": "Win back now: personal message and a time-limited offer",
    "Can't lose them": "Big spenders going quiet: call them, find out why",
    "Hibernating": "Low-cost reactivation campaign; don't over-discount",
    "Needs attention": "Recommend products based on past purchases",
}


def _score(values: pd.Series, reverse: bool = False) -> pd.Series:
    """Quintile score 1-5 using ranks (robust to ties and small groups)."""
    ranks = values.rank(method="first", ascending=not reverse)
    return pd.qcut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int) if len(values) >= 5 else pd.Series(3, index=values.index)


def segment_name(r: int, f: int, m: int) -> str:
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r <= 2 and (f >= 4 or m >= 4) and m >= 4:
        return "Can't lose them"
    if r <= 2 and f >= 3:
        return "At risk"
    if r >= 3 and f >= 4:
        return "Loyal"
    if r >= 4 and f <= 1:
        return "New customers"
    if r >= 3 and f >= 2:
        return "Potential loyalists"
    if r <= 2 and f <= 2:
        return "Hibernating"
    return "Needs attention"


def rfm(lines: pd.DataFrame, as_of: pd.Timestamp | None = None) -> pd.DataFrame:
    if lines.empty:
        return pd.DataFrame(columns=["customer", "recency_days", "frequency", "monetary", "R", "F", "M", "segment"])
    as_of = as_of or lines["order_date"].max() + pd.Timedelta(days=1)
    g = lines.groupby(["customer_id", "customer"])
    out = pd.DataFrame({"last_order": g["order_date"].max(), "frequency": g["order_id"].nunique(),
                        "monetary": g["revenue"].sum()}).reset_index()
    out["recency_days"] = (as_of - out["last_order"]).dt.days
    out["R"] = _score(out["recency_days"], reverse=True)   # fewer days = better
    out["F"] = _score(out["frequency"])
    out["M"] = _score(out["monetary"])
    out["segment"] = [segment_name(r, f, m) for r, f, m in zip(out["R"], out["F"], out["M"], strict=True)]
    out["action"] = out["segment"].map(SEGMENTS)
    return out.drop(columns="customer_id").sort_values("monetary", ascending=False).reset_index(drop=True)


def segment_summary(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return pd.DataFrame(columns=["segment", "customers", "revenue", "revenue_share", "avg_recency_days", "action"])
    g = table.groupby("segment")
    out = pd.DataFrame({"customers": g.size(), "revenue": g["monetary"].sum(),
                        "avg_recency_days": g["recency_days"].mean().round(0),
                        "avg_orders": g["frequency"].mean().round(1)}).reset_index()
    out["revenue_share"] = out["revenue"] / out["revenue"].sum()
    out["action"] = out["segment"].map(SEGMENTS)
    return out.sort_values("revenue", ascending=False).reset_index(drop=True).replace({np.nan: None})
