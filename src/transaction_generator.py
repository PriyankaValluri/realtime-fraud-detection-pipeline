"""Synthetic card transactions, with a few fraud patterns mixed in.

Everything here is made up. Card IDs are tokens like card_tok_001,
never real card numbers. I inject known fraud patterns on purpose so
I can check that each rule in the engine actually catches something.
"""

from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta

# A few cities with rough coordinates, for the impossible-travel rule.
CITIES = {
    "Dallas": (32.7767, -96.7970),
    "Chicago": (41.8781, -87.6298),
    "New York": (40.7128, -74.0060),
    "Seattle": (47.6062, -122.3321),
    "Miami": (25.7617, -80.1918),
    "Denver": (39.7392, -104.9903),
}

MERCHANTS = [
    ("FreshMart Grocery", "grocery"),
    ("City Fuel Station", "fuel"),
    ("Bean There Coffee", "coffee"),
    ("Metro Pharmacy", "pharmacy"),
    ("Online Bookstore", "online_retail"),
    ("Home Goods Store", "retail"),
    ("StreamMusic", "subscription"),
    ("QuickRide", "transport"),
]

FIELDS = ["txn_id", "card_id", "customer_id", "timestamp", "amount",
          "currency", "merchant", "category", "city", "country",
          "latitude", "longitude", "device_id", "channel", "status"]


def make_txn(counter, card, customer, when, amount, city, device,
             merchant=None, status="approved", channel="pos"):
    name, category = merchant or MERCHANTS[counter % len(MERCHANTS)]
    lat, lon = CITIES[city]
    return {
        "txn_id": f"txn_{counter:05d}",
        "card_id": card,
        "customer_id": customer,
        "timestamp": when.isoformat(timespec="seconds"),
        "amount": round(amount, 2),
        "currency": "USD",
        "merchant": name,
        "category": category,
        "city": city,
        "country": "US",
        "latitude": lat,
        "longitude": lon,
        "device_id": device,
        "channel": channel,
        "status": status,
    }


def generate(seed=42, normal_count=120):
    """Return a list of transactions sorted by time.

    Normal spending for a handful of cards, plus five injected patterns:
    a velocity burst, one very large purchase, impossible travel,
    a new device spending big, and repeated declines.
    """
    rng = random.Random(seed)
    start = datetime(2026, 12, 20, 8, 0, 0)
    cards = [
        ("card_tok_001", "cust_001", "Dallas", "device_home_1"),
        ("card_tok_002", "cust_002", "Chicago", "device_home_2"),
        ("card_tok_003", "cust_003", "Seattle", "device_home_3"),
        ("card_tok_004", "cust_004", "Denver", "device_home_4"),
        ("card_tok_005", "cust_005", "Miami", "device_home_5"),
        ("card_tok_006", "cust_006", "New York", "device_home_6"),
    ]
    txns = []
    counter = 1

    # Normal everyday spending, spread across the day.
    for i in range(normal_count):
        card, customer, city, device = cards[i % len(cards)]
        when = start + timedelta(minutes=rng.randint(0, 600))
        amount = rng.uniform(4, 220)
        txns.append(make_txn(counter, card, customer, when, amount, city,
                             device, merchant=rng.choice(MERCHANTS)))
        counter += 1

    # Pattern 1: velocity burst on card_tok_001 — 6 quick purchases.
    burst_start = start + timedelta(hours=3)
    for i in range(6):
        txns.append(make_txn(counter, "card_tok_001", "cust_001",
                             burst_start + timedelta(minutes=i * 2),
                             180 + i * 40, "Dallas", "device_home_1",
                             merchant=("Electronics Outlet", "electronics")))
        counter += 1

    # Pattern 2: one very large purchase on card_tok_002.
    txns.append(make_txn(counter, "card_tok_002", "cust_002",
                         start + timedelta(hours=4), 4200.00, "Chicago",
                         "device_home_2",
                         merchant=("Luxury Watch Store", "luxury")))
    counter += 1

    # Pattern 3: impossible travel — Seattle, then Miami 40 minutes later.
    txns.append(make_txn(counter, "card_tok_003", "cust_003",
                         start + timedelta(hours=5), 65.00, "Seattle",
                         "device_home_3"))
    counter += 1
    txns.append(make_txn(counter, "card_tok_003", "cust_003",
                         start + timedelta(hours=5, minutes=40), 310.00,
                         "Miami", "device_home_3",
                         merchant=("Beach Resort Shop", "retail")))
    counter += 1

    # Pattern 4: new device, big amount, on card_tok_004.
    txns.append(make_txn(counter, "card_tok_004", "cust_004",
                         start + timedelta(hours=6), 950.00, "Denver",
                         "device_unknown_99",
                         merchant=("Online Electronics", "online_retail"),
                         channel="online"))
    counter += 1

    # Pattern 5: three declines, then another attempt, on card_tok_005.
    decline_start = start + timedelta(hours=7)
    for i in range(3):
        txns.append(make_txn(counter, "card_tok_005", "cust_005",
                             decline_start + timedelta(minutes=i * 4),
                             500.00, "Miami", "device_home_5",
                             merchant=("ATM Withdrawal", "atm"),
                             status="declined", channel="atm"))
        counter += 1
    txns.append(make_txn(counter, "card_tok_005", "cust_005",
                         decline_start + timedelta(minutes=15),
                         450.00, "Miami", "device_home_5",
                         merchant=("ATM Withdrawal", "atm"), channel="atm"))
    counter += 1

    txns.sort(key=lambda t: t["timestamp"])
    return txns


def write_csv(transactions, path):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(transactions)


def write_json(transactions, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(transactions, fh, indent=2)


if __name__ == "__main__":
    data = generate()
    write_csv(data, "sample_data/transactions.csv")
    write_json(data, "sample_data/transactions.json")
    print(f"Wrote {len(data)} synthetic transactions to sample_data/")
