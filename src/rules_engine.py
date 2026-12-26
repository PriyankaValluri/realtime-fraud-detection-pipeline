"""Rule-based fraud checks for a stream of card transactions.

I kept this deliberately simple. No machine learning, no black box.
Each rule looks at one transaction plus what we have already seen for
that card, and either raises an alert with a plain-English reason or
lets the transaction through. That way I can explain every alert.
"""

from __future__ import annotations

import math
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# Thresholds live here so they are easy to find and tune.
# They are learning values, not tuned on real bank data.
VELOCITY_MAX_TXNS = 5          # this many transactions ...
VELOCITY_WINDOW = timedelta(minutes=10)   # ... inside this window
HIGH_AMOUNT = 1500.00          # single transaction above this
NEW_DEVICE_AMOUNT = 500.00     # new device + amount above this
MAX_TRAVEL_KMH = 900.0         # faster than a plane = suspicious
DECLINE_MAX = 3                # this many declines ...
DECLINE_WINDOW = timedelta(minutes=30)    # ... inside this window


def parse_time(value):
    """Accept an ISO string or a datetime and return a datetime."""
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


def haversine_km(lat1, lon1, lat2, lon2):
    """Distance between two points on Earth, in kilometres."""
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


@dataclass
class Alert:
    txn_id: str
    card_id: str
    rule: str
    severity: str
    reason: str
    amount: float
    timestamp: str

    def as_dict(self):
        return {
            "txn_id": self.txn_id,
            "card_id": self.card_id,
            "rule": self.rule,
            "severity": self.severity,
            "reason": self.reason,
            "amount": self.amount,
            "timestamp": self.timestamp,
        }


@dataclass
class CardState:
    """What we remember about one card while the stream runs."""

    recent: deque = field(default_factory=deque)       # (time, txn) pairs
    declines: deque = field(default_factory=deque)     # decline times
    known_devices: set = field(default_factory=set)
    last_location: tuple | None = None                 # (lat, lon, time, city)


class FraudRulesEngine:
    """Stateful rules engine. Feed transactions in time order."""

    def __init__(self):
        self.state = defaultdict(CardState)
        self.seen_txn_ids = set()

    def process(self, txn):
        """Check one transaction. Returns a list of Alert objects."""
        txn_id = txn["txn_id"]
        # Kafka can deliver the same message twice, so skip repeats.
        if txn_id in self.seen_txn_ids:
            return []
        self.seen_txn_ids.add(txn_id)

        card_id = txn["card_id"]
        state = self.state[card_id]
        now = parse_time(txn["timestamp"])
        amount = float(txn["amount"])
        alerts = []

        def add(rule, severity, reason):
            alerts.append(Alert(txn_id, card_id, rule, severity, reason,
                                amount, txn["timestamp"]))

        # Rule 1: velocity — too many transactions in a short window.
        # Classic stolen-card behaviour: test the card, then drain it fast.
        while state.recent and now - state.recent[0][0] > VELOCITY_WINDOW:
            state.recent.popleft()
        if len(state.recent) + 1 >= VELOCITY_MAX_TXNS:
            add("velocity", "high",
                f"{len(state.recent) + 1} transactions in "
                f"{int(VELOCITY_WINDOW.total_seconds() // 60)} minutes on one card")

        # Rule 2: single high amount.
        if amount > HIGH_AMOUNT:
            add("high_amount", "medium",
                f"single transaction of {amount:.2f} is above the "
                f"{HIGH_AMOUNT:.2f} threshold")

        # Rule 3: impossible travel — two places, not enough time between.
        lat, lon = txn.get("latitude"), txn.get("longitude")
        if lat is not None and lon is not None and state.last_location:
            prev_lat, prev_lon, prev_time, prev_city = state.last_location
            hours = (now - prev_time).total_seconds() / 3600
            distance = haversine_km(prev_lat, prev_lon, float(lat), float(lon))
            if hours > 0 and distance / hours > MAX_TRAVEL_KMH:
                add("impossible_travel", "high",
                    f"card used in {prev_city} and then {txn.get('city', 'elsewhere')} "
                    f"({distance:.0f} km apart) {hours * 60:.0f} minutes later")

        # Rule 4: new device with a large amount.
        # A new device alone is normal. A new device spending big is not.
        device = txn.get("device_id")
        if (device and state.known_devices
                and device not in state.known_devices
                and amount > NEW_DEVICE_AMOUNT):
            add("new_device_high_amount", "high",
                f"first transaction from device {device} is {amount:.2f}, "
                f"above the {NEW_DEVICE_AMOUNT:.2f} new-device threshold")

        # Rule 5: repeated declines, then another attempt.
        # Someone guessing PINs or testing limits often leaves declines.
        while state.declines and now - state.declines[0] > DECLINE_WINDOW:
            state.declines.popleft()
        if len(state.declines) >= DECLINE_MAX:
            add("repeated_declines", "medium",
                f"{len(state.declines)} declined attempts in the last "
                f"{int(DECLINE_WINDOW.total_seconds() // 60)} minutes before this one")

        # Update state after checking, so a transaction never flags itself.
        state.recent.append((now, txn))
        if txn.get("status") == "declined":
            state.declines.append(now)
        if device:
            state.known_devices.add(device)
        if lat is not None and lon is not None and txn.get("status") != "declined":
            state.last_location = (float(lat), float(lon), now, txn.get("city", "unknown"))

        return alerts

    def process_many(self, transactions):
        alerts = []
        for txn in sorted(transactions, key=lambda t: t["timestamp"]):
            alerts.extend(self.process(txn))
        return alerts
