"""Business analytics computed from the order lines of ONE organization.

``load_lines`` runs a single SQL query (always filtered by organization_id)
and returns one row per order line with revenue, cost and profit. All other
functions are pure pandas on that frame, which keeps them easy to test.

Definitions
-----------
* gross sales   = quantity x unit_price
* discount      = gross sales x discount
* revenue       = gross sales - discount        (net sales)
* COGS          = quantity x unit_cost
* gross profit  = revenue - COGS ;  margin = gross profit / revenue
* AOV           = revenue / number of orders
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Customer, Order, OrderLine, Product


@dataclass
class Filters:
    date_from: date | None = None
    date_to: date | None = None
    regions: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    channels: tuple[str, ...] = ()


def load_lines(db: Session, org_id: int, f: Filters | None = None, apply_dates: bool = True) -> pd.DataFrame:
    f = f or Filters()
    stmt = (select(Order.id.label("order_id"), Order.code.label("order_code"), Order.order_date, Order.region,
                   Order.channel, Customer.id.label("customer_id"), Customer.name.label("customer"),
                   Customer.segment, Product.id.label("product_id"), Product.name.label("product"), Product.category,
                   OrderLine.quantity, OrderLine.unit_price, OrderLine.unit_cost, OrderLine.discount)
            .join(OrderLine, OrderLine.order_id == Order.id)
            .join(Product, Product.id == OrderLine.product_id)
            .join(Customer, Customer.id == Order.customer_id)
            .where(Order.organization_id == org_id))
    if apply_dates and f.date_from:
        stmt = stmt.where(Order.order_date >= f.date_from)
    if apply_dates and f.date_to:
        stmt = stmt.where(Order.order_date <= f.date_to)
    if f.regions:
        stmt = stmt.where(Order.region.in_(f.regions))
    if f.categories:
        stmt = stmt.where(Product.category.in_(f.categories))
    if f.channels:
        stmt = stmt.where(Order.channel.in_(f.channels))
    df = pd.DataFrame(db.execute(stmt).mappings().all())
    if df.empty:
        return pd.DataFrame(columns=["order_id", "order_date", "region", "channel", "customer_id", "customer", "segment",
                                     "product_id", "product", "category", "quantity", "unit_price", "unit_cost",
                                     "discount", "gross_sales", "discount_amount", "revenue", "cogs", "profit"])
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["gross_sales"] = df["quantity"] * df["unit_price"]
    df["discount_amount"] = df["gross_sales"] * df["discount"]
    df["revenue"] = df["gross_sales"] - df["discount_amount"]
    df["cogs"] = df["quantity"] * df["unit_cost"]
    df["profit"] = df["revenue"] - df["cogs"]
    return df


# ------------------------------------------------------------------- KPIs
def _totals(df: pd.DataFrame) -> dict:
    revenue = float(df["revenue"].sum())
    orders = int(df["order_id"].nunique())
    profit = float(df["profit"].sum())
    return {"revenue": revenue, "profit": profit, "margin": profit / revenue if revenue else 0.0,
            "orders": orders, "aov": revenue / orders if orders else 0.0,
            "customers": int(df["customer_id"].nunique()), "units": int(df["quantity"].sum()),
            "discounts": float(df["discount_amount"].sum())}


def previous_period(start: pd.Timestamp, end: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The comparison period.

    Whole calendar months (e.g. a quarter or a year) are compared with the same number of
    months just before, so 2025 is compared with 2024 even though 2024 has 366 days.
    Any other range is compared with the same number of days just before it.
    """
    if start.day == 1 and end == end + pd.offsets.MonthEnd(0):
        months = (end.year - start.year) * 12 + end.month - start.month + 1
        return start - pd.DateOffset(months=months), start - timedelta(days=1)
    length = end - start + timedelta(days=1)
    return start - length, start - timedelta(days=1)


def kpis(all_lines: pd.DataFrame, date_from: date, date_to: date) -> dict:
    """KPIs for [date_from, date_to] and the change vs the previous period of equal length.

    ``all_lines`` must not be date-filtered, so the previous period and the
    'new customers' calculation can look back in time.
    """
    if all_lines.empty:
        return {"current": _totals(all_lines), "previous": _totals(all_lines), "change": {}, "new_customers": 0}
    start, end = pd.Timestamp(date_from), pd.Timestamp(date_to)
    prev_start, prev_end = previous_period(start, end)
    cur = all_lines[(all_lines["order_date"] >= start) & (all_lines["order_date"] <= end)]
    prev = all_lines[(all_lines["order_date"] >= prev_start) & (all_lines["order_date"] <= prev_end)]
    c, p = _totals(cur), _totals(prev)
    change = {}
    for k in c:
        if k == "margin":
            change[k] = c[k] - p[k]  # percentage points
        else:
            change[k] = (c[k] - p[k]) / p[k] if p[k] else None
    first_order = all_lines.groupby("customer_id")["order_date"].min()
    new_customers = int(((first_order >= start) & (first_order <= end)).sum())
    return {"current": c, "previous": p, "change": change, "new_customers": new_customers,
            "period": {"from": start.date().isoformat(), "to": end.date().isoformat(),
                       "previous_from": prev_start.date().isoformat(), "previous_to": prev_end.date().isoformat()}}


def monthly(df: pd.DataFrame) -> pd.DataFrame:
    """Monthly P&L: gross sales, discounts, revenue, COGS, gross profit, margin, orders."""
    if df.empty:
        return pd.DataFrame(columns=["month", "gross_sales", "discounts", "revenue", "cogs", "profit", "margin", "orders"])
    g = df.groupby(df["order_date"].dt.to_period("M"))
    out = pd.DataFrame({"gross_sales": g["gross_sales"].sum(), "discounts": g["discount_amount"].sum(),
                        "revenue": g["revenue"].sum(), "cogs": g["cogs"].sum(), "profit": g["profit"].sum(),
                        "orders": g["order_id"].nunique()})
    out["margin"] = out["profit"] / out["revenue"].replace(0, np.nan)
    out.index = out.index.to_timestamp()
    return out.reset_index(names="month")


def yearly_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Revenue per month, one column per year (for year-over-year charts)."""
    if df.empty:
        return pd.DataFrame()
    t = df.assign(year=df["order_date"].dt.year, m=df["order_date"].dt.month)
    return t.pivot_table(index="m", columns="year", values="revenue", aggfunc="sum").reset_index()


def by_dimension(df: pd.DataFrame, dim: str) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=[dim, "revenue", "profit", "margin", "orders", "share"])
    g = df.groupby(dim)
    out = pd.DataFrame({"revenue": g["revenue"].sum(), "profit": g["profit"].sum(), "orders": g["order_id"].nunique(),
                        "units": g["quantity"].sum()})
    out["margin"] = out["profit"] / out["revenue"].replace(0, np.nan)
    out["share"] = out["revenue"] / out["revenue"].sum()
    return out.sort_values("revenue", ascending=False).reset_index()


def product_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Per product: revenue, profit, margin, units, and growth (last 90 days vs the 90 before)."""
    if df.empty:
        return pd.DataFrame(columns=["product", "category", "revenue", "profit", "margin", "units", "growth", "status"])
    out = df.groupby(["product_id", "product", "category"]).agg(
        revenue=("revenue", "sum"), profit=("profit", "sum"), units=("quantity", "sum"),
        orders=("order_id", "nunique"), avg_discount=("discount", "mean")).reset_index()
    out["margin"] = out["profit"] / out["revenue"].replace(0, np.nan)
    end = df["order_date"].max()
    recent = df[df["order_date"] > end - pd.Timedelta(days=90)].groupby("product_id")["revenue"].sum()
    before = df[(df["order_date"] <= end - pd.Timedelta(days=90)) &
                (df["order_date"] > end - pd.Timedelta(days=180))].groupby("product_id")["revenue"].sum()
    out["growth"] = out["product_id"].map((recent - before) / before.replace(0, np.nan))
    rev_q = out["revenue"].quantile(0.75)
    median_margin = out["margin"].median()

    def status(r) -> str:
        if r["margin"] < 0:
            return "Loss-making"
        if r["revenue"] >= rev_q and r["margin"] >= median_margin:
            return "Star"
        if pd.notna(r["growth"]) and r["growth"] <= -0.25:
            return "Declining"
        if r["margin"] < median_margin * 0.6:
            return "Low margin"
        return "Steady"
    out["status"] = out.apply(status, axis=1)
    return out.drop(columns="product_id").sort_values("revenue", ascending=False).reset_index(drop=True)


def top_customers(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["customer", "revenue", "orders", "profit"])
    out = df.groupby(["customer_id", "customer", "segment"]).agg(
        revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"),
        last_order=("order_date", "max")).reset_index()
    return out.sort_values("revenue", ascending=False).head(n).drop(columns="customer_id").reset_index(drop=True)


def filter_options(df: pd.DataFrame) -> dict:
    if df.empty:
        return {"regions": [], "categories": [], "channels": [], "date_min": None, "date_max": None}
    return {"regions": sorted(df["region"].unique()), "categories": sorted(df["category"].unique()),
            "channels": sorted(df["channel"].unique()),
            "date_min": df["order_date"].min().date().isoformat(), "date_max": df["order_date"].max().date().isoformat()}
