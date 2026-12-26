-- Queries an analyst would run after alerts land in the warehouse.

-- 1. Open alerts, most severe and most recent first.
SELECT alert_id, card_id, rule_name, severity, reason, amount, txn_timestamp
FROM fraud_alerts
WHERE alert_status = 'open'
ORDER BY CASE severity WHEN 'high' THEN 0 ELSE 1 END, txn_timestamp DESC;

-- 2. Everything a card did around an alert (30 minutes before/after).
--    Replace the card and timestamp with the alert you are investigating.
SELECT txn_id, txn_timestamp, amount, merchant, city, device_id, status
FROM transactions
WHERE card_id = 'card_tok_001'
  AND txn_timestamp BETWEEN TIMESTAMP '2026-12-20 10:30:00'
                        AND TIMESTAMP '2026-12-20 11:30:00'
ORDER BY txn_timestamp;

-- 3. Which rules fire the most, and how often are they false positives?
--    This is how I would decide which threshold to tune first.
SELECT rule_name,
       COUNT(*) AS alerts,
       SUM(CASE WHEN alert_status = 'false_positive' THEN 1 ELSE 0 END)
           AS false_positives,
       ROUND(100.0 * SUM(CASE WHEN alert_status = 'false_positive'
                              THEN 1 ELSE 0 END) / COUNT(*), 1)
           AS false_positive_pct
FROM fraud_alerts
GROUP BY rule_name
ORDER BY alerts DESC;

-- 4. Cards with alerts from more than one rule — usually the real fraud.
SELECT card_id,
       COUNT(DISTINCT rule_name) AS rules_triggered,
       COUNT(*) AS alert_count,
       SUM(amount) AS flagged_amount
FROM fraud_alerts
GROUP BY card_id
HAVING COUNT(DISTINCT rule_name) > 1
ORDER BY rules_triggered DESC, flagged_amount DESC;

-- 5. Decline rate by merchant category (possible testing attacks).
SELECT category,
       COUNT(*) AS attempts,
       SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) AS declines,
       ROUND(100.0 * SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END)
             / COUNT(*), 1) AS decline_pct
FROM transactions
GROUP BY category
ORDER BY decline_pct DESC;

-- 6. Daily alert volume, to spot spikes.
SELECT DATE(txn_timestamp) AS alert_date,
       COUNT(*) AS alerts,
       SUM(amount) AS flagged_amount
FROM fraud_alerts
GROUP BY DATE(txn_timestamp)
ORDER BY alert_date;
