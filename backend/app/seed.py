"""Demo organization with SYNTHETIC sales data (not a real business).

Creates "Nile Home Store (demo)" with three users (admin / analyst /
viewer) and three years of generated orders with growth, seasonality
(Ramadan, back-to-school, November sales), customer churn, a product whose
sales decline and a product that loses money after discounts, so every
dashboard feature has something real to find in the data.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Customer, Order, OrderLine, Organization, Product, User
from .security import hash_password

DEMO_ORG = "Nile Home Store (demo)"
DEMO_USERS = [("admin@nilehome.example", "Demo Admin", "admin"),
              ("analyst@nilehome.example", "Demo Analyst", "analyst"),
              ("viewer@nilehome.example", "Demo Viewer", "viewer")]

PRODUCTS = [  # sku, name, category, price, cost
    ("K-01", "Air Fryer 4L", "Kitchen", 3200, 2250), ("K-02", "Blender Pro", "Kitchen", 1800, 1150),
    ("K-03", "Coffee Maker", "Kitchen", 2600, 1700), ("K-04", "Non-stick Pan Set", "Kitchen", 1400, 780),
    ("K-05", "Electric Kettle", "Kitchen", 650, 420), ("E-01", "Smart TV 50\"", "Electronics", 16500, 13900),
    ("E-02", "Soundbar", "Electronics", 4200, 3100), ("E-03", "Wi-Fi Router", "Electronics", 1500, 1050),
    ("E-04", "Robot Vacuum", "Electronics", 9800, 7600), ("F-01", "Office Chair", "Furniture", 3900, 2400),
    ("F-02", "Bookshelf", "Furniture", 2300, 1350), ("F-03", "Dining Table", "Furniture", 11500, 7700),
    ("F-04", "Bed Side Table", "Furniture", 1600, 900), ("D-01", "Wall Mirror", "Home Decor", 1100, 520),
    ("D-02", "LED Floor Lamp", "Home Decor", 1350, 700), ("D-03", "Rug 160x230", "Home Decor", 2800, 1500),
    ("D-04", "Curtain Set", "Home Decor", 950, 480), ("C-01", "Steam Mop", "Cleaning", 2100, 1450),
    ("C-02", "Laundry Basket", "Cleaning", 300, 140), ("C-03", "Storage Boxes x3", "Cleaning", 450, 210),
]
POPULARITY = np.array([9, 6, 5, 7, 8, 3, 3, 5, 2, 4, 3, 1, 3, 4, 4, 2, 5, 3, 6, 6], dtype=float)
REGIONS = {"Greater Cairo": .42, "Alexandria": .18, "Delta": .16, "Canal": .08, "Upper Egypt": .16}
CHANNELS = {"Online": .45, "Store": .4, "Marketplace": .15}
SEASON = {1: .9, 2: .85, 3: 1.25, 4: 1.2, 5: .9, 6: .95, 7: 1.0, 8: 1.0, 9: 1.15, 10: 1.0, 11: 1.45, 12: 1.15}
FIRST = ["Ahmed", "Mona", "Omar", "Sara", "Youssef", "Nour", "Karim", "Laila", "Mahmoud", "Hana", "Tarek", "Dina",
         "Mostafa", "Salma", "Khaled", "Mariam", "Amr", "Farida", "Hassan", "Yasmin"]
LAST = ["Hassan", "Ali", "Mostafa", "Ibrahim", "Saad", "Fathy", "Nabil", "Adel", "Samir", "Fawzy", "Gamal", "Hamdy"]


def create_demo(db: Session, password: str, start: date = date(2023, 1, 1), end: date = date(2025, 12, 31),
                seed: int = 11) -> Organization:
    existing = db.scalar(select(Organization).where(Organization.name == DEMO_ORG))
    if existing:
        return existing
    rng = np.random.default_rng(seed)
    org = Organization(name=DEMO_ORG, currency="EGP")
    db.add(org); db.flush()
    pw = hash_password(password)
    for email, name, role in DEMO_USERS:
        db.add(User(organization_id=org.id, email=email, full_name=name, role=role, password_hash=pw))

    products = []
    for sku, name, cat, price, cost in PRODUCTS:
        p = Product(organization_id=org.id, sku=sku, name=name, category=cat)
        db.add(p); products.append((p, price, cost))
    db.flush()

    n_customers = 700
    customers = []
    for i in range(n_customers):
        c = Customer(organization_id=org.id, code=f"C-{i:04d}",
                     name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                     segment=rng.choice(["Consumer", "Consumer", "Consumer", "Small business"]))
        db.add(c); customers.append(c)
    db.flush()
    # each customer: join date, loyalty (orders per year), churn date
    joined = [start + timedelta(days=int(rng.integers(0, (end - start).days - 30))) for _ in customers]
    loyalty = rng.gamma(1.4, 1.6, n_customers) + 0.3
    churn = [j + timedelta(days=int(rng.exponential(500))) for j in joined]
    regions = rng.choice(list(REGIONS), n_customers, p=list(REGIONS.values()))

    total_days = (end - start).days
    order_no = 0
    rows = []
    for day in range(total_days + 1):
        d = start + timedelta(days=day)
        growth = 1 + 0.45 * day / total_days
        lam = 7.5 * growth * SEASON[d.month] * (1.15 if d.weekday() in (3, 4) else 1.0)
        for _ in range(rng.poisson(lam)):
            active = [i for i in rng.choice(n_customers, 12, replace=False) if joined[i] <= d <= churn[i]]
            if not active:
                continue
            ci = max(active, key=lambda i: loyalty[i] * rng.random())
            order_no += 1
            order = Order(organization_id=org.id, code=f"SO-{100000 + order_no}", customer_id=customers[ci].id,
                          order_date=d, region=str(regions[ci]),
                          channel=str(rng.choice(list(CHANNELS), p=list(CHANNELS.values()))))
            rows.append(order)
            pop = POPULARITY.copy()
            pop[1] *= max(0.15, 1 - 1.6 * max(0, day / total_days - 0.6))  # Blender Pro declines in the last 40%
            for pi in rng.choice(len(products), int(rng.integers(1, 4)), replace=False, p=pop / pop.sum()):
                prod, price, cost = products[pi]
                discount = float(rng.choice([0, 0, 0, .05, .1, .15], p=[.4, .15, .1, .15, .12, .08]))
                if prod.sku == "E-01":  # TVs: heavy promotion, thin margin -> often sold at a loss
                    discount = float(rng.choice([.1, .15, .2]))
                if d.month == 11:
                    discount = max(discount, .1)
                price_t = price * (1 + 0.12 * day / total_days)  # yearly price increases
                cost_t = cost * (1 + 0.14 * day / total_days)
                order.lines.append(OrderLine(product_id=prod.id, quantity=int(rng.choice([1, 1, 1, 2, 2, 3])),
                                             unit_price=round(price_t, 2), unit_cost=round(cost_t, 2),
                                             discount=discount))
    for chunk_start in range(0, len(rows), 2000):
        db.add_all(rows[chunk_start:chunk_start + 2000])
        db.flush()
    db.commit()
    return org
