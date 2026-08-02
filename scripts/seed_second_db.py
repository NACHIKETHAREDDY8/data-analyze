"""Seeds a second, unrelated database to prove nothing is tied to `sales.orders`.

Different domain (a public library), different collections, different field
names, different drift: `due_date` is missing on ~8% of loans, `pages` is stored
as a string on ~25% of books, and `member.tier` is nested two levels deep.

Run it, then point MONGO_DB at it and ask questions with no code changes:

    python -m scripts.seed_second_db
    # then set MONGO_DB=library in .env and restart the backend
"""

import random
from datetime import datetime, timedelta

from faker import Faker
from pymongo import MongoClient

from backend import config

fake = Faker()
random.seed(7)

DB_NAME = "library"
GENRES = ["Fiction", "History", "Science", "Poetry", "Biography", "Technology"]
BRANCHES = ["Central", "Riverside", "Hilltop", "Eastgate"]
N_BOOKS = 400
N_LOANS = 3000
START = datetime.now() - timedelta(days=200)


def make_book(i: int) -> dict:
    page_count = random.randint(90, 900)
    doc = {
        "book_id": i,
        "title": fake.sentence(nb_words=3).rstrip("."),
        "author": fake.name(),
        "genre": random.choice(GENRES),
        # ~25% store pages as a string with a unit suffix
        "pages": f"{page_count} pp." if random.random() < 0.25 else page_count,
        "branch": random.choice(BRANCHES),
    }
    if random.random() < 0.9:  # rating absent on ~10%
        doc["rating"] = round(random.uniform(2.0, 5.0), 1)
    return doc


def make_loan(i: int) -> dict:
    checkout = START + timedelta(days=random.randint(0, 200))
    doc = {
        "loan_id": i,
        "book_id": random.randint(0, N_BOOKS - 1),
        "checkout_date": checkout.strftime("%Y-%m-%d"),
        "member": {
            "name": fake.name(),
            "tier": random.choice(["standard", "student", "senior"]),
        },
    }
    # due_date missing on ~8% of loans
    if random.random() < 0.92:
        doc["due_date"] = (checkout + timedelta(days=21)).strftime("%Y-%m-%d")
    if random.random() < 0.7:
        doc["returned"] = random.random() < 0.85
    return doc


def main():
    client = MongoClient(config.MONGO_URI)
    db = client[DB_NAME]

    db.books.drop()
    db.loans.drop()
    db.books.insert_many([make_book(i) for i in range(N_BOOKS)])
    db.loans.insert_many([make_loan(i) for i in range(N_LOANS)])

    print(f"Seeded {N_BOOKS} books and {N_LOANS} loans into {DB_NAME}")
    print(f"Collections now in {DB_NAME}: {db.list_collection_names()}")
    print(f"\nTo use it: set MONGO_DB={DB_NAME} in .env and restart the backend.")


if __name__ == "__main__":
    main()
