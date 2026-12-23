"""Dashboard endpoints. Every query is scoped to the caller's organization.

Common query parameters: ``date_from`` / ``date_to`` (default: the last 12
months of available data) and repeatable ``region``, ``category``,
``channel`` filters.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import any_member
from ..models import Order, User
from ..services import analytics as A
from ..services.forecast import forecast as run_forecast
from ..services.recommendations import recommendations as run_recommendations
from ..services.segmentation import rfm, segment_summary
from ..services.serialize import clean_dict, records

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

# A dashboard page calls several endpoints with the same filters. Keep the last few
# loaded order-line frames in memory. The key includes a cheap "data version" (order count
# and highest order id), so an import invalidates the cache automatically.
_CACHE: OrderedDict[tuple, pd.DataFrame] = OrderedDict()
_CACHE_SIZE = 32
_lock = threading.Lock()


def cached_lines(db: Session, org_id: int, f: A.Filters) -> pd.DataFrame:
    version = db.execute(select(func.count(Order.id), func.max(Order.id)).where(Order.organization_id == org_id)).one()
    key = (org_id, f.regions, f.categories, f.channels, tuple(version))
    with _lock:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
    df = A.load_lines(db, org_id, f, apply_dates=False)
    with _lock:
        _CACHE[key] = df
        while len(_CACHE) > _CACHE_SIZE:
            _CACHE.popitem(last=False)
    return df


@dataclass
class Scope:
    user: User
    all_lines: pd.DataFrame  # filtered by region/category/channel, NOT by date
    lines: pd.DataFrame      # also filtered by date
    date_from: date | None
    date_to: date | None

    @property
    def currency(self) -> str:
        return self.user.organization.currency


def scope(date_from: date | None = None, date_to: date | None = None,
          region: list[str] = Query(default=[]), category: list[str] = Query(default=[]),
          channel: list[str] = Query(default=[]),
          user: User = Depends(any_member), db: Session = Depends(get_db)) -> Scope:
    f = A.Filters(regions=tuple(region), categories=tuple(category), channels=tuple(channel))
    all_lines = cached_lines(db, user.organization_id, f)
    if all_lines.empty:
        return Scope(user, all_lines, all_lines, date_from, date_to)
    end = pd.Timestamp(date_to) if date_to else all_lines["order_date"].max().normalize()
    start = pd.Timestamp(date_from) if date_from else (end - pd.DateOffset(years=1) + pd.Timedelta(days=1))
    lines = all_lines[(all_lines["order_date"] >= start) & (all_lines["order_date"] <= end)]
    return Scope(user, all_lines, lines, start.date(), end.date())


@router.get("/filters")
def filters(user: User = Depends(any_member), db: Session = Depends(get_db)):
    lines = cached_lines(db, user.organization_id, A.Filters())
    out = A.filter_options(lines)
    out.update(organization=user.organization.name, currency=user.organization.currency)
    return clean_dict(out)


@router.get("/kpis")
def kpis(s: Scope = Depends(scope)):
    if s.all_lines.empty:
        return {"empty": True}
    return clean_dict(A.kpis(s.all_lines, s.date_from, s.date_to))


@router.get("/monthly")
def monthly(s: Scope = Depends(scope)):
    return records(A.monthly(s.lines))


@router.get("/yoy")
def year_over_year(s: Scope = Depends(scope)):
    """Revenue per calendar month for every year in the (non date-filtered) data."""
    t = A.yearly_comparison(s.all_lines)
    if t.empty:
        return {"years": [], "rows": []}
    years = [int(c) for c in t.columns if c != "m"]
    rows = [{"month": int(r["m"]), **{str(y): (None if pd.isna(r[y]) else float(r[y])) for y in years}}
            for _, r in t.iterrows()]
    return {"years": years, "rows": rows}


@router.get("/breakdown")
def breakdown(dim: Literal["region", "category", "channel", "segment"] = "region", s: Scope = Depends(scope)):
    return records(A.by_dimension(s.lines, dim))


@router.get("/products")
def products(s: Scope = Depends(scope)):
    return records(A.product_performance(s.lines))


@router.get("/customers")
def customers(n: int = Query(10, ge=1, le=100), s: Scope = Depends(scope)):
    return records(A.top_customers(s.lines, n))


@router.get("/segments")
def segments(s: Scope = Depends(scope)):
    """RFM segmentation on the selected period."""
    table = rfm(s.lines)
    return {"summary": records(segment_summary(table)), "customers": records(table.head(200))}


@router.get("/forecast")
def forecast(horizon: int = Query(6, ge=1, le=12), s: Scope = Depends(scope)):
    """Forecast from ALL history (respecting region/category/channel filters), not just the date window."""
    return clean_dict(run_forecast(s.all_lines, horizon=horizon))


@router.get("/recommendations")
def recommendations(s: Scope = Depends(scope)):
    if s.all_lines.empty:
        return []
    k = A.kpis(s.all_lines, s.date_from, s.date_to)
    return clean_dict(run_recommendations(s.lines, k, s.currency))
