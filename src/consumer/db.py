
"""PostgreSQL persistence for scored transactions and fraud alerts."""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

import psycopg2
from psycopg2.extras import Json, RealDictCursor

from ..config import DATABASE_URL


def parse_event_time(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


@contextmanager
def get_connection(database_url: str = DATABASE_URL) -> Iterator[Any]:
    connection = psycopg2.connect(database_url)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def upsert_transaction(connection, event: dict[str, Any]) -> None:
    """Insert or update a scored transaction row."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO transactions (
                transaction_id,
                customer_id,
                event_time,
                amount,
                category,
                source,
                fraud_probability,
                fraud_prediction,
                risk_level,
                model_version,
                reason_codes,
                streaming_features
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (transaction_id) DO UPDATE SET
                fraud_probability = EXCLUDED.fraud_probability,
                fraud_prediction = EXCLUDED.fraud_prediction,
                risk_level = EXCLUDED.risk_level,
                model_version = EXCLUDED.model_version,
                reason_codes = EXCLUDED.reason_codes,
                streaming_features = EXCLUDED.streaming_features
            """,
            (
                event["event_id"],
                str(event["customer_id"]),
                parse_event_time(event["event_time"]),
                float(event["amount"]),
                event.get("category"),
                event.get("source", "credit_card"),
                float(event["fraud_probability"]),
                bool(event["fraud_prediction"]),
                event.get("risk_level"),
                event.get("model_version"),
                Json(event.get("reason_codes", [])),
                Json(event.get("streaming_features")),
            ),
        )


def insert_alert(connection, event: dict[str, Any]) -> int | None:
    """Insert a fraud alert linked to an existing transaction."""
    upsert_transaction(connection, event)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO fraud_alerts (
                transaction_id,
                customer_id,
                fraud_probability,
                risk_level,
                reason_codes,
                status
            )
            VALUES (%s, %s, %s, %s, %s, 'OPEN')
            ON CONFLICT (transaction_id) DO NOTHING
            RETURNING alert_id
            """,
            (
                event["event_id"],
                str(event["customer_id"]),
                float(event["fraud_probability"]),
                event.get("risk_level"),
                Json(event.get("reason_codes", [])),
            ),
        )
        row = cursor.fetchone()
        return int(row[0]) if row else None


def fetch_dashboard_counts(
    connection,
    source: str | None = None,
) -> dict[str, int | float]:
    source_filter = ""
    params: list[Any] = []
    if source:
        source_filter = " WHERE source = %s"
        params.append(source)

    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            f"""
            SELECT
                COUNT(*) AS total_transactions,
                COUNT(*) FILTER (WHERE fraud_prediction) AS flagged_transactions,
                (
                    SELECT COUNT(*)
                    FROM fraud_alerts fa
                    JOIN transactions tx ON tx.transaction_id = fa.transaction_id
                    WHERE fa.status = 'OPEN'
                    {" AND tx.source = %s" if source else ""}
                ) AS open_alerts
            FROM transactions
            {source_filter}
            """,
            params + ([source] if source else []),
        )
        row = cursor.fetchone()

    total_transactions = int(row["total_transactions"])
    flagged_transactions = int(row["flagged_transactions"])
    open_alerts = int(row["open_alerts"])
    fraud_rate = (
        flagged_transactions / total_transactions if total_transactions else 0.0
    )

    return {
        "total_transactions": total_transactions,
        "flagged_transactions": flagged_transactions,
        "open_alerts": open_alerts,
        "fraud_rate": round(fraud_rate, 6),
    }
