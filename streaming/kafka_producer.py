"""Publish synthetic transactions to a Kafka topic.

In a real system this producer would be the payment gateway. Here it
just replays my generated transactions so the Spark job has something
to read. Run Kafka first (see docker-compose.yml), then:

    pip install kafka-python
    python streaming/kafka_producer.py
"""

from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.transaction_generator import generate

TOPIC = os.environ.get("KAFKA_TOPIC", "card-transactions")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")


def main():
    try:
        from kafka import KafkaProducer
    except ImportError:
        print("kafka-python is not installed. Run: pip install kafka-python")
        print("Or just run the local demo: python src/local_simulation.py")
        return

    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8"),
    )
    transactions = generate()
    for txn in transactions:
        # Key by card so all events for one card land on the same
        # partition and stay in order. The rules engine needs that.
        producer.send(TOPIC, key=txn["card_id"], value=txn)
        time.sleep(0.05)  # slow it down so I can watch it stream
    producer.flush()
    producer.close()
    print(f"Sent {len(transactions)} transactions to topic '{TOPIC}'")


if __name__ == "__main__":
    main()
