"""Seeds a messy `orders` collection so the self-healing loop has real work to do.

Deliberately reproduces the PRD's schema example: `revenue` stored as a string
with a currency symbol on some documents (triggers F2), `discount_pct` missing
on ~6% of documents (triggers F1), `sales_rep` missing on ~1%.

Run once before a demo: `python scripts/seed_data.py`
"""

import random
from datetime import datetime, timedelta

from faker import Faker
from pymongo import MongoClient

from backend import config

fake = Faker()
random.seed(42)

CITIES = ["Mumbai", "Bengaluru", "Delhi", "Chennai", "Hyderabad", "Pune", "Kolkata", "Ahmedabad"]
N_DOCS = 6000
START_DATE = datetime.now() - timedelta(days=365)


def make_order(i: int) -> dict:
    revenue_value = round(random.uniform(500, 60000), 2)
    # ~30% of documents store revenue as a formatted string instead of a number
    if random.random() < 0.30:
        revenue = f"₹{revenue_value:,.0f}"
    else:
        revenue = revenue_value

    order_date = START_DATE + timedelta(days=random.randint(0, 365))

    doc = {
        "order_date": order_date.strftime("%Y-%m-%d"),
        "city": random.choice(CITIES),
        "revenue": revenue,
        "customer": {"name": fake.name(), "city": random.choice(CITIES)},
    }

    # discount_pct present on ~94% of documents
    if random.random() < 0.94:
        doc["discount_pct"] = round(random.uniform(0, 25), 1)

    # sales_rep present on ~99% of documents
    if random.random() < 0.99:
        doc["sales_rep"] = fake.name()

    return doc


def main():
    client = MongoClient(config.MONGO_URI)
    db = client[config.MONGO_DB]

    db.orders.drop()
    db.orders.insert_many([make_order(i) for i in range(N_DOCS)])

    print(f"Seeded {N_DOCS} documents into {config.MONGO_DB}.orders")
    print(f"Collections now in {config.MONGO_DB}: {db.list_collection_names()}")


if __name__ == "__main__":
    main()
