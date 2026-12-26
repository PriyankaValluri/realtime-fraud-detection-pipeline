-- Warehouse tables for the fraud pipeline.
-- Written in plain standard SQL so it works in BigQuery / Snowflake /
-- Postgres with small type tweaks. Card IDs are tokens, never real
-- card numbers.

CREATE TABLE IF NOT EXISTS transactions (
    txn_id       VARCHAR(32)  NOT NULL,
    card_id      VARCHAR(32)  NOT NULL,   -- token, e.g. card_tok_001
    customer_id  VARCHAR(32)  NOT NULL,
    txn_timestamp TIMESTAMP   NOT NULL,
    amount       DECIMAL(12, 2) NOT NULL,
    currency     VARCHAR(3)   NOT NULL,
    merchant     VARCHAR(128),
    category     VARCHAR(64),
    city         VARCHAR(64),
    country      VARCHAR(2),
    latitude     DECIMAL(9, 6),
    longitude    DECIMAL(9, 6),
    device_id    VARCHAR(64),
    channel      VARCHAR(16),             -- pos / online / atm
    status       VARCHAR(16),             -- approved / declined
    ingested_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (txn_id)
);

CREATE TABLE IF NOT EXISTS fraud_alerts (
    alert_id     VARCHAR(64)  NOT NULL,
    txn_id       VARCHAR(32)  NOT NULL,
    card_id      VARCHAR(32)  NOT NULL,
    rule_name    VARCHAR(64)  NOT NULL,   -- velocity, high_amount, ...
    severity     VARCHAR(16)  NOT NULL,   -- medium / high
    reason       VARCHAR(512) NOT NULL,   -- plain-English explanation
    amount       DECIMAL(12, 2) NOT NULL,
    txn_timestamp TIMESTAMP   NOT NULL,
    alert_status VARCHAR(16) DEFAULT 'open',  -- open / confirmed / false_positive
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (alert_id)
);

-- Helpful indexes for investigation queries.
CREATE INDEX IF NOT EXISTS idx_txn_card_time
    ON transactions (card_id, txn_timestamp);
CREATE INDEX IF NOT EXISTS idx_alert_card_time
    ON fraud_alerts (card_id, txn_timestamp);
CREATE INDEX IF NOT EXISTS idx_alert_rule
    ON fraud_alerts (rule_name, alert_status);
