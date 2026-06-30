CREATE TABLE IF NOT EXISTS transactions (
    transaction_id VARCHAR(255) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    category VARCHAR(64),
    source VARCHAR(32) NOT NULL,
    fraud_probability NUMERIC(8, 6) NOT NULL,
    fraud_prediction BOOLEAN NOT NULL,
    risk_level VARCHAR(16),
    model_version VARCHAR(64),
    reason_codes JSONB NOT NULL DEFAULT '[]'::jsonb,
    streaming_features JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_transactions_customer_id
    ON transactions (customer_id);

CREATE INDEX IF NOT EXISTS idx_transactions_event_time
    ON transactions (event_time DESC);

CREATE INDEX IF NOT EXISTS idx_transactions_fraud_prediction
    ON transactions (fraud_prediction);

CREATE INDEX IF NOT EXISTS idx_transactions_source
    ON transactions (source);

CREATE TABLE IF NOT EXISTS fraud_alerts (
    alert_id SERIAL PRIMARY KEY,
    transaction_id VARCHAR(255) NOT NULL UNIQUE REFERENCES transactions (transaction_id),
    customer_id VARCHAR(64) NOT NULL,
    fraud_probability NUMERIC(8, 6) NOT NULL,
    risk_level VARCHAR(16),
    reason_codes JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fraud_alerts_status_check CHECK (
        status IN (
            'OPEN',
            'UNDER_REVIEW',
            'CONFIRMED_FRAUD',
            'FALSE_POSITIVE',
            'RESOLVED'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_fraud_alerts_customer_id
    ON fraud_alerts (customer_id);

CREATE INDEX IF NOT EXISTS idx_fraud_alerts_status
    ON fraud_alerts (status);

CREATE TABLE IF NOT EXISTS fraud_reviews (
    review_id SERIAL PRIMARY KEY,
    alert_id INTEGER NOT NULL REFERENCES fraud_alerts (alert_id),
    reviewer_name VARCHAR(128) NOT NULL,
    review_status VARCHAR(32) NOT NULL,
    review_notes TEXT,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fraud_reviews_alert_id
    ON fraud_reviews (alert_id);
