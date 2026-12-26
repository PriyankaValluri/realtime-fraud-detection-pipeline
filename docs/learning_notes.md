# Learning notes

I am learning data engineering by building small projects on my own,
with AI help for code structure and documentation. This file is what
I actually took away from this one, in my own words, so I can explain
it in an interview without bluffing.

## What I was trying to learn

- How real-time processing differs from the batch pipelines I know.
- What Kafka really does: topics, partitions, keys, ordering.
- How Spark Structured Streaming reads a stream in micro-batches.
- How a fraud system remembers recent behaviour per card (state).
- How to write detection rules that a human analyst can trust.

## Key ideas I can now explain

- **Why the Kafka message key is the card ID.** Kafka only guarantees
  order inside one partition. Keying by card sends all of a card's
  events to the same partition, in order. Without that, the velocity
  and travel rules would compare events in the wrong sequence.
- **Micro-batches.** Spark Structured Streaming does not process one
  event at a time; it collects a few seconds of events and runs a
  small batch. `foreachBatch` let me reuse my Python rules engine on
  each batch instead of rewriting rules in Spark SQL.
- **State windows.** For velocity I only need the last 10 minutes per
  card, so old events are dropped from a small queue. Keeping
  everything forever would grow memory until the job dies.
- **Idempotency.** Kafka delivery is at-least-once, so duplicates
  happen. Remembering seen transaction IDs stops a duplicate from
  looking like fraud.
- **Explainable alerts.** Each alert carries a sentence like "card
  used in Seattle and then Miami (4396 km apart) 40 minutes later".
  An analyst can act on that. A bare score of 0.87 would not help
  anyone, which is why I started with rules instead of ML.

## Problems I hit

- My first demo raised more alerts than the patterns I injected. A
  normal transaction landing inside the same window as an injected
  burst also flagged. That is alert noise, and it is a real
  production problem, not a bug in my test data. I left it visible
  and put alert suppression on the improvement list.
- The new-device rule flagged a card's very first transaction until I
  added the condition that the card must already have known devices.
  A first device is not a "new" device.
- The travel rule needed care about which transaction updates the
  last location. Declined attempts should not move the card on the
  map, so only approved transactions update it.

## What I would do differently / next

- Use Spark stateful streaming so state survives restarts instead of
  living in one Python process.
- Per-card amount baselines instead of one global threshold.
- Alert suppression and an analyst feedback loop (confirmed vs false
  positive) feeding threshold tuning.
- Write alerts to the warehouse from the streaming job; the tables
  and queries are already written in `sql/`.
- After the rules are solid, try a simple ML model on the same data
  and compare honestly where each approach wins.
