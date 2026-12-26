"""Suppress repeat fraud alerts for the same card and rule.

The rules engine can fire the same rule on consecutive transactions inside
one window. That is correct detection, but noisy for whoever reviews alerts.
This small component keeps the first alert and suppresses repeats for a
configurable cooldown period. Transactions themselves are never dropped;
only duplicate alert notifications are held back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class AlertSuppressor:
    cooldown_minutes: int = 30
    _last_alert_at: dict[tuple[str, str], datetime] = field(default_factory=dict)

    def should_alert(self, card_id: str, rule_name: str, event_time: datetime) -> bool:
        """Return True if this alert should be sent now."""
        key = (card_id, rule_name)
        last = self._last_alert_at.get(key)
        if last is not None and event_time - last < timedelta(minutes=self.cooldown_minutes):
            return False
        self._last_alert_at[key] = event_time
        return True

    def reset(self) -> None:
        self._last_alert_at.clear()
