import unittest
from datetime import datetime, timedelta

from src.alert_suppression import AlertSuppressor


class TestAlertSuppressor(unittest.TestCase):
    def setUp(self):
        self.suppressor = AlertSuppressor(cooldown_minutes=30)
        self.t0 = datetime(2026, 1, 1, 10, 0, 0)

    def test_first_alert_is_sent(self):
        self.assertTrue(self.suppressor.should_alert("card-1", "velocity", self.t0))

    def test_repeat_inside_cooldown_is_suppressed(self):
        self.suppressor.should_alert("card-1", "velocity", self.t0)
        self.assertFalse(
            self.suppressor.should_alert("card-1", "velocity", self.t0 + timedelta(minutes=5))
        )

    def test_alert_after_cooldown_is_sent_again(self):
        self.suppressor.should_alert("card-1", "velocity", self.t0)
        self.assertTrue(
            self.suppressor.should_alert("card-1", "velocity", self.t0 + timedelta(minutes=31))
        )

    def test_different_rule_is_not_suppressed(self):
        self.suppressor.should_alert("card-1", "velocity", self.t0)
        self.assertTrue(
            self.suppressor.should_alert("card-1", "high_amount", self.t0 + timedelta(minutes=1))
        )

    def test_different_card_is_not_suppressed(self):
        self.suppressor.should_alert("card-1", "velocity", self.t0)
        self.assertTrue(
            self.suppressor.should_alert("card-2", "velocity", self.t0 + timedelta(minutes=1))
        )


if __name__ == "__main__":
    unittest.main()
