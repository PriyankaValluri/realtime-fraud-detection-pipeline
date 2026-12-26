# Real-Time Fraud Detection with Kafka and Spark

A learning project by Priyanka Valluri. I am a data engineer, and I built this on my own (with AI help for code structure) to learn how real-time fraud detection actually works — not just the theory.

Everything here uses synthetic transactions. Card IDs are tokens like `card_tok_001`, never real card numbers. The detection is rule-based on purpose: no machine learning, no black box. Every alert comes with a plain-English reason that I can explain.

## Why I built this

Batch pipelines are what I know best. Fraud does not wait for a nightly batch — by the time a report runs, the money is gone. I wanted to understand the streaming side: how a transaction moves from a payment system into Kafka, how Spark reads it within seconds, and how a system remembers what a card did five minutes ago so it can spot something wrong.

## Fraud patterns I wanted to catch

| Rule | What it catches |
|---|---|
| Velocity | Many transactions in a few minutes — a stolen card being drained fast |
| High amount | One purchase far above normal spending |
| Impossible travel | Card used in two far-apart cities with no time to travel between them |
| New device + high amount | First transaction from an unknown device is a big one |
| Repeated declines | Several declines, then another attempt — someone testing the card |

Each rule, its threshold, and the false-positive trade-off is explained in [docs/fraud_rules.md](docs/fraud_rules.md).

## Architecture

```mermaid
flowchart LR
    A[Transaction producer<br/>payment events] -->|JSON, keyed by card| B[(Kafka topic<br/>card-transactions)]
    B --> C[Spark Structured<br/>Streaming job]
    C --> D[Rules engine<br/>state per card]
    D -->|alert + reason| E[Fraud alerts table]
    C -->|every transaction| F[Transactions table]
    E --> G[Analyst investigation<br/>queries]
    F --> G
```

The same rules engine runs in two places: inside the Spark job for streaming, and locally in a plain Python simulation so I can test the logic on my laptop without a cluster. I did not want the rule logic written twice.

## How the data flows

1. The producer sends each transaction as JSON to the Kafka topic, keyed by card ID so one card's events stay in order on one partition.
2. Spark Structured Streaming reads the topic in small micro-batches and parses the JSON against a fixed schema.
3. Each transaction goes through the rules engine, which keeps state per card: recent transactions, recent declines, known devices, and last known location.
4. If a rule fires, an alert is written with the rule name, severity, and a human-readable reason.
5. All transactions and alerts land in warehouse tables (see [sql/ddl.sql](sql/ddl.sql)) so an analyst can investigate with SQL (see [sql/investigation_queries.sql](sql/investigation_queries.sql)).

## Tech stack

- **Kafka** — event streaming (local Docker setup included)
- **Spark Structured Streaming** (PySpark) — stream processing
- **Python** — rules engine, synthetic data generator, local simulation, tests
- **SQL** — warehouse tables and investigation queries
- **Docker Compose** — local Kafka + Zookeeper

## Repository structure

```
├── src/
│   ├── rules_engine.py          # the 5 fraud rules, state per card
│   ├── transaction_generator.py # synthetic data + injected fraud patterns
│   └── local_simulation.py      # run everything locally, no cluster
├── streaming/
│   ├── kafka_producer.py        # publishes transactions to Kafka
│   ├── spark_fraud_job.py       # Spark Structured Streaming job
│   └── docker-compose.yml       # local Kafka
├── sql/
│   ├── ddl.sql                  # transactions + fraud_alerts tables
│   └── investigation_queries.sql
├── sample_data/                 # 134 synthetic transactions (CSV + JSON)
├── tests/                       # 19 unit tests
├── config/config.example.yml
└── docs/                        # fraud rules, learning notes, runbook
```

## Run the local demo (no Kafka or Spark needed)

```bash
python3 src/local_simulation.py
python3 -m unittest discover -s tests -v
```

Sample output from the demo:

```
Processed 134 transactions from sample_data/transactions.csv
Raised 8 alerts

[HIGH  ] 2026-12-20T11:08:00  card_tok_001  $340.00  velocity: 5 transactions in 10 minutes on one card
[MEDIUM] 2026-12-20T12:00:00  card_tok_002  $4,200.00  high_amount: single transaction of 4200.00 is above the 1500.00 threshold
[HIGH  ] 2026-12-20T13:40:00  card_tok_003  $310.00  impossible_travel: card used in Seattle and then Miami (4396 km apart) 40 minutes later
[HIGH  ] 2026-12-20T14:00:00  card_tok_004  $950.00  new_device_high_amount: first transaction from device device_unknown_99 is 950.00, above the 500.00 new-device threshold
[MEDIUM] 2026-12-20T15:15:00  card_tok_005  $450.00  repeated_declines: 3 declined attempts in the last 30 minutes before this one
```

The generator injects one known pattern per rule, so I can verify each rule catches what it should. A couple of extra alerts also fire when a normal transaction lands right after an injected pattern — that taught me something real about alert noise, which I wrote about below.

## Run it with Kafka and Spark

```bash
# 1. Start local Kafka
docker compose -f streaming/docker-compose.yml up -d

# 2. Send synthetic transactions to the topic
pip install kafka-python
python3 streaming/kafka_producer.py

# 3. Run the Spark streaming job (needs a Spark install)
spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.0 \
    streaming/spark_fraud_job.py
```

## Problems I faced

- **State is the hard part, not the rules.** Each rule is a few lines. Remembering what a card did in the last 10 minutes, which devices it normally uses, and where it was last seen — that is the real work. I used small per-card windows that drop old events so memory does not grow forever.
- **Duplicate messages.** Kafka can deliver the same event twice. Without a check, one duplicated transaction could look like velocity fraud. The engine remembers transaction IDs it has seen and skips repeats.
- **Order matters.** If transactions arrive out of order, the travel rule compares the wrong pair of cities. Keying Kafka messages by card ID keeps one card's events in order, and the local simulation sorts by timestamp.
- **Alert noise is real.** My first demo run raised extra alerts: a normal transaction right after an injected fraud pattern still sat inside the same time window, so it flagged too. Real systems deal with this using alert suppression and analyst feedback. I kept the behaviour visible instead of hiding it, and noted suppression as a next step.
- **Thresholds are guesses.** 5 transactions in 10 minutes, $1,500 high amount — I picked round learning values. On real data these would be tuned per customer segment using false-positive rates, which is why I wrote the investigation query that measures them.

## What I learned

- How Kafka partitioning and message keys protect ordering per card.
- How Spark Structured Streaming micro-batches work, and what `foreachBatch` is good for.
- Why streaming state needs a plan: my engine keeps state in memory, which is fine for learning but would not survive a restart or scale across executors. Production would use Spark stateful streaming or a state store.
- How to design rules an analyst can trust: every alert explains itself in one sentence.
- Writing tests per rule first made tuning thresholds much less scary.

More detail in [docs/learning_notes.md](docs/learning_notes.md). Day-to-day operation notes are in [docs/runbook.md](docs/runbook.md).

## What I want to improve next

- Move state into Spark stateful streaming so it survives restarts.
- Alert suppression: do not re-alert the same card and rule every minute.
- Per-card spending baselines, so "high amount" means high for that customer.
- Write alerts to a warehouse table from the Spark job (DDL is ready).
- A small dashboard of alert volume and false-positive rate by rule.
- Later, compare rules against a simple ML model and see where each one wins.

## Honest notes

This is a self-learning project with synthetic data. The Kafka/Spark code is written to run against the included Docker setup, and the rules engine, generator, simulation, and tests all run locally. It is not a production fraud system and the thresholds are not tuned on real bank data.
