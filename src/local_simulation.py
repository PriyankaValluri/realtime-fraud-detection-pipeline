"""Run the fraud rules locally, no Kafka or Spark cluster needed.

This is how I test the idea on my laptop: generate synthetic
transactions (or read the sample CSV), push them through the rules
engine one by one in time order, and print the alerts. The streaming
version in streaming/ does the same thing with Kafka and Spark.
"""

from __future__ import annotations

import csv
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.rules_engine import FraudRulesEngine
from src.transaction_generator import generate


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["amount"] = float(row["amount"])
        row["latitude"] = float(row["latitude"])
        row["longitude"] = float(row["longitude"])
    return rows


def run(transactions):
    engine = FraudRulesEngine()
    alerts = engine.process_many(transactions)
    return alerts


def main():
    sample = os.path.join(os.path.dirname(__file__), "..",
                          "sample_data", "transactions.csv")
    if os.path.exists(sample):
        transactions = load_csv(sample)
        source = "sample_data/transactions.csv"
    else:
        transactions = generate()
        source = "generated in memory"

    alerts = run(transactions)
    print(f"Processed {len(transactions)} transactions from {source}")
    print(f"Raised {len(alerts)} alerts\n")
    for alert in alerts:
        print(f"[{alert.severity.upper():6}] {alert.timestamp}  "
              f"{alert.card_id}  ${alert.amount:,.2f}  "
              f"{alert.rule}: {alert.reason}")
    print("\nAlerts by rule:")
    for rule, count in sorted(Counter(a.rule for a in alerts).items()):
        print(f"  {rule}: {count}")


if __name__ == "__main__":
    main()
