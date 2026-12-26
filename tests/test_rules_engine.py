"""One test class per fraud rule, plus normal behaviour checks."""

import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.rules_engine import FraudRulesEngine, haversine_km

BASE = datetime(2026, 12, 20, 10, 0, 0)
_counter = [0]


def txn(minutes=0, amount=50.0, city="Dallas", lat=32.7767, lon=-96.7970,
        device="device_home_1", status="approved", card="card_tok_001"):
    _counter[0] += 1
    return {
        "txn_id": f"test_{_counter[0]:04d}",
        "card_id": card,
        "customer_id": "cust_001",
        "timestamp": (BASE + timedelta(minutes=minutes)).isoformat(),
        "amount": amount,
        "currency": "USD",
        "merchant": "Test Store",
        "category": "retail",
        "city": city,
        "country": "US",
        "latitude": lat,
        "longitude": lon,
        "device_id": device,
        "channel": "pos",
        "status": status,
    }


def rules_of(alerts):
    return [a.rule for a in alerts]


class TestNormalBehaviour(unittest.TestCase):
    def test_normal_spending_raises_no_alerts(self):
        engine = FraudRulesEngine()
        alerts = []
        for i in range(4):
            alerts += engine.process(txn(minutes=i * 60, amount=40 + i * 10))
        self.assertEqual(alerts, [])

    def test_duplicate_txn_id_is_ignored(self):
        engine = FraudRulesEngine()
        first = txn(amount=5000.0)
        self.assertIn("high_amount", rules_of(engine.process(first)))
        # Same message delivered again by Kafka: no second alert.
        self.assertEqual(engine.process(dict(first)), [])


class TestVelocityRule(unittest.TestCase):
    def test_five_quick_transactions_flag(self):
        engine = FraudRulesEngine()
        alerts = []
        for i in range(5):
            alerts += engine.process(txn(minutes=i * 2, amount=100.0))
        self.assertIn("velocity", rules_of(alerts))

    def test_spread_out_transactions_do_not_flag(self):
        engine = FraudRulesEngine()
        alerts = []
        for i in range(5):
            alerts += engine.process(txn(minutes=i * 30, amount=100.0))
        self.assertNotIn("velocity", rules_of(alerts))


class TestHighAmountRule(unittest.TestCase):
    def test_large_purchase_flags(self):
        engine = FraudRulesEngine()
        alerts = engine.process(txn(amount=4200.0))
        self.assertIn("high_amount", rules_of(alerts))

    def test_amount_at_threshold_does_not_flag(self):
        engine = FraudRulesEngine()
        alerts = engine.process(txn(amount=1500.0))
        self.assertNotIn("high_amount", rules_of(alerts))


class TestImpossibleTravelRule(unittest.TestCase):
    def test_seattle_then_miami_flags(self):
        engine = FraudRulesEngine()
        engine.process(txn(minutes=0, city="Seattle",
                           lat=47.6062, lon=-122.3321))
        alerts = engine.process(txn(minutes=40, city="Miami",
                                    lat=25.7617, lon=-80.1918))
        self.assertIn("impossible_travel", rules_of(alerts))

    def test_same_city_does_not_flag(self):
        engine = FraudRulesEngine()
        engine.process(txn(minutes=0))
        alerts = engine.process(txn(minutes=20))
        self.assertNotIn("impossible_travel", rules_of(alerts))

    def test_haversine_dallas_to_chicago(self):
        distance = haversine_km(32.7767, -96.7970, 41.8781, -87.6298)
        self.assertTrue(1200 < distance < 1350)


class TestNewDeviceRule(unittest.TestCase):
    def test_new_device_big_amount_flags(self):
        engine = FraudRulesEngine()
        engine.process(txn(minutes=0, amount=30.0))
        alerts = engine.process(txn(minutes=60, amount=950.0,
                                    device="device_unknown_99"))
        self.assertIn("new_device_high_amount", rules_of(alerts))

    def test_new_device_small_amount_is_fine(self):
        engine = FraudRulesEngine()
        engine.process(txn(minutes=0, amount=30.0))
        alerts = engine.process(txn(minutes=60, amount=25.0,
                                    device="device_new_phone"))
        self.assertNotIn("new_device_high_amount", rules_of(alerts))

    def test_first_ever_device_is_not_flagged(self):
        engine = FraudRulesEngine()
        alerts = engine.process(txn(amount=950.0, device="device_first"))
        self.assertNotIn("new_device_high_amount", rules_of(alerts))


class TestRepeatedDeclinesRule(unittest.TestCase):
    def test_three_declines_then_attempt_flags(self):
        engine = FraudRulesEngine()
        for i in range(3):
            engine.process(txn(minutes=i * 4, amount=500.0, status="declined"))
        alerts = engine.process(txn(minutes=15, amount=450.0))
        self.assertIn("repeated_declines", rules_of(alerts))

    def test_one_decline_does_not_flag(self):
        engine = FraudRulesEngine()
        engine.process(txn(minutes=0, status="declined"))
        alerts = engine.process(txn(minutes=5))
        self.assertNotIn("repeated_declines", rules_of(alerts))


if __name__ == "__main__":
    unittest.main()
