"""Import sales from a CSV/Excel file into one organization.

Expected columns (one row per order line; names are case-insensitive):
order_id, order_date, customer_id, customer_name, region, channel, sku,
product_name, category, quantity, unit_price, unit_cost, discount
(customer_segment and city are optional). Rows are validated; invalid rows
are reported with their line number and skipped, valid rows are imported.
Re-importing an order_id that already exists is skipped (no duplicates).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Customer, Order, OrderLine, Product

REQUIRED = ["order_id", "order_date", "customer_id", "region", "sku", "product_name", "category", "quantity",
            "unit_price", "unit_cost"]
OPTIONAL = {"customer_name": None, "channel": "Unknown", "discount": 0.0, "customer_segment": None, "city": None}


class SalesImportError(ValueError):
    pass


@dataclass
class ImportReport:
    rows: int = 0
    orders_added: int = 0
    lines_added: int = 0
    orders_skipped_existing: int = 0
    errors: list[str] = field(default_factory=list)


def read_file(raw: bytes, filename: str) -> pd.DataFrame:
    try:
        if filename.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(raw))
        else:
            df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig")
    except Exception as exc:
        raise SalesImportError(f"Could not read the file: {exc}") from exc
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise SalesImportError(f"Missing columns: {', '.join(missing)}")
    for col, default in OPTIONAL.items():
        if col not in df.columns:
            df[col] = default
    return df


def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    errors = []
    df = df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    for col in ("quantity", "unit_price", "unit_cost", "discount"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["discount"] = df["discount"].fillna(0.0)
    df.loc[df["discount"] > 1, "discount"] = df["discount"] / 100  # "10" means 10%
    bad = pd.Series(False, index=df.index)
    checks = [
        (df["order_date"].isna(), "invalid order_date"),
        (df["quantity"].isna() | (df["quantity"] <= 0), "quantity must be a positive number"),
        (df["unit_price"].isna() | (df["unit_price"] < 0), "unit_price must be >= 0"),
        (df["unit_cost"].isna() | (df["unit_cost"] < 0), "unit_cost must be >= 0"),
        ((df["discount"] < 0) | (df["discount"] > 1), "discount must be between 0 and 1"),
        (df[["order_id", "customer_id", "sku"]].isna().any(axis=1), "order_id, customer_id and sku are required"),
    ]
    for mask, msg in checks:
        for idx in df.index[mask & ~bad][:20]:
            errors.append(f"Row {idx + 2}: {msg}")
        bad |= mask
    return df[~bad], errors


def import_sales(db: Session, org_id: int, df: pd.DataFrame) -> ImportReport:
    report = ImportReport(rows=len(df))
    clean, report.errors = validate(df)
    customers = {c.code: c for c in db.scalars(select(Customer).where(Customer.organization_id == org_id))}
    products = {p.sku: p for p in db.scalars(select(Product).where(Product.organization_id == org_id))}
    existing = set(db.scalars(select(Order.code).where(Order.organization_id == org_id)))
    for code, rows in clean.groupby(clean["order_id"].astype(str), sort=False):
        if code in existing:
            report.orders_skipped_existing += 1
            continue
        first = rows.iloc[0]
        ckey = str(first["customer_id"])
        cust = customers.get(ckey)
        if cust is None:
            cust = Customer(organization_id=org_id, code=ckey, name=str(first["customer_name"] or ckey),
                            segment=first["customer_segment"] if pd.notna(first["customer_segment"]) else None,
                            city=first["city"] if pd.notna(first["city"]) else None)
            db.add(cust); db.flush(); customers[ckey] = cust
        order = Order(organization_id=org_id, code=code, customer_id=cust.id, order_date=first["order_date"].date(),
                      region=str(first["region"]), channel=str(first["channel"]))
        db.add(order); db.flush()
        for _, r in rows.iterrows():
            sku = str(r["sku"])
            prod = products.get(sku)
            if prod is None:
                prod = Product(organization_id=org_id, sku=sku, name=str(r["product_name"]), category=str(r["category"]))
                db.add(prod); db.flush(); products[sku] = prod
            db.add(OrderLine(order_id=order.id, product_id=prod.id, quantity=int(r["quantity"]),
                             unit_price=float(r["unit_price"]), unit_cost=float(r["unit_cost"]),
                             discount=float(r["discount"])))
            report.lines_added += 1
        existing.add(code)
        report.orders_added += 1
    return report


TEMPLATE = pd.DataFrame([{
    "order_id": "SO-1001", "order_date": "2025-01-15", "customer_id": "C-001", "customer_name": "Ahmed Hassan",
    "customer_segment": "Consumer", "city": "Cairo", "region": "Greater Cairo", "channel": "Online", "sku": "SKU-01",
    "product_name": "Air Fryer 4L", "category": "Kitchen", "quantity": 2, "unit_price": 3200, "unit_cost": 2300,
    "discount": 0.1}])
