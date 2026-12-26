# Runbook

How to run this project and what to check when something looks off.

## Local demo (fastest check)

```bash
python3 src/local_simulation.py
python3 -m unittest discover -s tests -v
```

Expected: 134 transactions processed, 8 alerts, all 5 rules firing,
19 tests passing. If the alert count changes, check whether the
generator seed or a threshold changed.

## Streaming version

```bash
# Start Kafka
docker compose -f streaming/docker-compose.yml up -d

# Send transactions
pip install kafka-python
python3 streaming/kafka_producer.py

# Run the Spark job
spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.0 \
    streaming/spark_fraud_job.py

# Stop Kafka when done
docker compose -f streaming/docker-compose.yml down
```

Environment variables: `KAFKA_BOOTSTRAP_SERVERS` (default
`localhost:9092`), `KAFKA_TOPIC` (default `card-transactions`),
`CHECKPOINT_DIR` (default `/tmp/fraud-checkpoint`).

## Regenerate sample data

```bash
python3 src/transaction_generator.py
```

This rewrites `sample_data/transactions.csv` and
`sample_data/transactions.json` with the same seed, so the output is
identical every time.

## Common problems

| Symptom | Likely cause | Check |
|---|---|---|
| Producer cannot connect | Kafka not up yet | `docker compose ps`, wait a few seconds after start |
| Spark job reads nothing | Topic name mismatch | `KAFKA_TOPIC` on producer and job must match |
| No alerts in streaming | Producer finished before job started and offsets start at latest | Start the Spark job first, or change `startingOffsets` to `earliest` |
| Too many alerts | Threshold too low for the data | See tuning steps in `docs/fraud_rules.md` |
| Duplicate alerts | Same transaction sent twice | Engine skips seen `txn_id` values; check the producer is not replaying |
| State lost after restart | Known limitation: state is in memory | Restart replays from checkpoint offsets; stateful streaming is a planned improvement |

## Safety notes

- Synthetic data only. Card IDs are tokens, never real card numbers.
- The Docker Kafka setup has no authentication. Local learning only.
- Thresholds are learning values, not tuned on real bank data.
