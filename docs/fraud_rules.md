# Fraud rules, explained

Every rule in `src/rules_engine.py`, why it exists, and what it gets
wrong. Thresholds are learning values — on real data I would tune
them using the false-positive query in
`sql/investigation_queries.sql`.

## 1. Velocity

- **Logic:** 5 or more transactions from one card inside 10 minutes.
- **Why:** A stolen card is usually tested with a small purchase, then
  used quickly before the owner notices and blocks it.
- **False positives:** Travel days, holiday shopping, buying tickets
  for a group. Real systems often allow-list known patterns or use a
  higher threshold for cards with a history of bursts.
- **Severity:** high.

## 2. High amount

- **Logic:** A single transaction above 1,500.
- **Why:** Simple safety net. Even if nothing else looks wrong, a very
  large purchase is worth a second look.
- **False positives:** Furniture, electronics, flights, medical bills.
  This rule alone would annoy good customers, which is why it is only
  medium severity and why a per-card baseline is on my improvement
  list — "high" should mean high for that customer.
- **Severity:** medium.

## 3. Impossible travel

- **Logic:** Distance between the last approved transaction location
  and this one, divided by the time between them, is above 900 km/h
  (faster than a passenger plane). Distance uses the haversine
  formula.
- **Why:** A physical card cannot be in Seattle and Miami 40 minutes
  apart. One of the two uses is not the owner.
- **False positives:** Online purchases recorded at the merchant's
  city instead of the customer's, VPN/location noise, a family member
  using a shared card in another city. I only update the last location
  on approved transactions, so a declined attempt cannot poison the
  next comparison.
- **Severity:** high.

## 4. New device + high amount

- **Logic:** The device has never been seen for this card, the card
  does have known devices, and the amount is above 500.
- **Why:** A new phone alone is normal. A new device immediately
  spending big looks like account takeover.
- **False positives:** A genuinely new phone plus a big first
  purchase. The fix in production is usually a step-up check (OTP /
  app confirmation) instead of a hard block.
- **Severity:** high.

## 5. Repeated declines

- **Logic:** 3 or more declined attempts in the last 30 minutes,
  followed by another attempt.
- **Why:** Someone testing a stolen card or guessing details leaves a
  trail of declines before one attempt goes through.
- **False positives:** A customer who forgot they hit a limit, or a
  merchant terminal retrying. Medium severity for that reason.
- **Severity:** medium.

## How I would tune these

1. Run the rules over historical data with known fraud labels.
2. Measure alert volume and false-positive rate per rule.
3. Adjust one threshold at a time and re-measure.
4. Combine weak signals: a medium alert from two rules on the same
   card is usually more serious than one high alert alone. The
   investigation queries include a check for exactly that.
