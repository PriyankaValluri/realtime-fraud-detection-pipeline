"""State handling and end-to-end checks on the synthetic data."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.local_simulation import run
from src.rules_engine import FraudRulesEngine
from src.transaction_generator import generate


class TestGeneratorAndSimulation(unittest.TestCase):
    def test_generator_is_deterministic(self):
        self.assertEqual(generate(seed=7), generate(seed=7))

    def test_sample_data_triggers_every_rule(self):
        alerts = run(generate())
        rules = {a.rule for a in alerts}
        self.assertEqual(rules, {
            "velocity",
            "high_amount",
            "impossible_travel",
            "new_device_high_amount",
            "repeated_declines",
        })

    def test_no_real_looking_card_numbers(self):
        for txn in generate():
            self.assertTrue(txn["card_id"].startswith("card_tok_"))

    def test_alerts_have_plain_english_reasons(self):
        for alert in run(generate()):
            self.assertTrue(len(alert.reason) > 20)
            self.assertIn(alert.severity, ("medium", "high"))


class TestStateIsolation(unittest.TestCase):
    def test_cards_do_not_share_state(self):
        engine = FraudRulesEngine()
        base = {
            "customer_id": "cust_x", "currency": "USD", "merchant": "Store",
            "category": "retail", "city": "Dallas", "country": "US",
            "latitude": 32.7767, "longitude": -96.7970,
            "device_id": "device_a", "channel": "pos", "status": "approved",
            "amount": 100.0,
        }
        # Four quick transactions on card A, one on card B.
        # Neither should hit the velocity threshold of five.
        alerts = []
        for i in range(4):
            alerts += engine.process({**base, "txn_id": f"a{i}",
                                      "card_id": "card_tok_a",
                                      "timestamp": f"2026-12-20T10:0{i}:00"})
        alerts += engine.process({**base, "txn_id": "b0",
                                  "card_id": "card_tok_b",
                                  "timestamp": "2026-12-20T10:04:00"})
        self.assertEqual(alerts, [])


if __name__ == "__main__":
    unittest.main()
