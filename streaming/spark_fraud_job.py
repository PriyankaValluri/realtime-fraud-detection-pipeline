"""Spark Structured Streaming job: Kafka in, fraud alerts out.

How I structured it: Spark reads the Kafka topic, parses the JSON,
and hands each micro-batch to the same FraudRulesEngine I test
locally. That keeps the rule logic in one place instead of writing
it twice, once in Python and once in Spark SQL.

One honest limitation: the engine keeps state in memory in this
learning version. In production I would use Spark stateful streaming
(mapGroupsWithState / flatMapGroupsWithState) or a state store so
state survives restarts and scales across executors. That is on my
improvement list in the README.

Run (with Kafka up via docker-compose):
    spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.0 \
        streaming/spark_fraud_job.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

TOPIC = os.environ.get("KAFKA_TOPIC", "card-transactions")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
CHECKPOINT = os.environ.get("CHECKPOINT_DIR", "/tmp/fraud-checkpoint")


def build_schema():
    from pyspark.sql.types import (DoubleType, StringType, StructField,
                                   StructType)
    return StructType([
        StructField("txn_id", StringType()),
        StructField("card_id", StringType()),
        StructField("customer_id", StringType()),
        StructField("timestamp", StringType()),
        StructField("amount", DoubleType()),
        StructField("currency", StringType()),
        StructField("merchant", StringType()),
        StructField("category", StringType()),
        StructField("city", StringType()),
        StructField("country", StringType()),
        StructField("latitude", DoubleType()),
        StructField("longitude", DoubleType()),
        StructField("device_id", StringType()),
        StructField("channel", StringType()),
        StructField("status", StringType()),
    ])


def main():
    try:
        from pyspark.sql import SparkSession
        from pyspark.sql.functions import col, from_json
    except ImportError:
        print("PySpark is not installed in this environment.")
        print("Run the local demo instead: python src/local_simulation.py")
        return

    from src.rules_engine import FraudRulesEngine

    spark = (SparkSession.builder
             .appName("realtime-fraud-detection")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")

    raw = (spark.readStream
           .format("kafka")
           .option("kafka.bootstrap.servers", BOOTSTRAP)
           .option("subscribe", TOPIC)
           .option("startingOffsets", "latest")
           .load())

    transactions = (raw
                    .select(from_json(col("value").cast("string"),
                                      build_schema()).alias("txn"))
                    .select("txn.*"))

    engine = FraudRulesEngine()

    def check_batch(batch_df, batch_id):
        rows = [row.asDict() for row in batch_df.collect()]
        alerts = engine.process_many(rows)
        for alert in alerts:
            print(f"ALERT [{alert.severity}] {alert.card_id} "
                  f"{alert.rule}: {alert.reason}")
        # In a fuller version I would write alerts and transactions to
        # warehouse tables here (see sql/ddl.sql), for example:
        # batch_df.write.mode("append").saveAsTable("transactions")

    query = (transactions.writeStream
             .foreachBatch(check_batch)
             .option("checkpointLocation", CHECKPOINT)
             .start())
    query.awaitTermination()


if __name__ == "__main__":
    main()
