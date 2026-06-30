
"""Read/write services backed by PostgreSQL and Redis."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import redis
from fastapi import HTTPException
from psycopg2.extras import RealDictCursor

from ..config import DATABASE_URL, REDIS_URL
from ..consumer.db import fetch_dashboard_counts, get_connection
from ..consumer.redis_cache import RedisCache
from .models import (
    AlertDetail,
    AlertSummary,
    CustomerRiskProfile,
    DashboardMetrics,
    FraudTrendPoint,
    ResolveRequest,
    ReviewRecord,
    ReviewRequest,
    RiskyCustomer,
    TransactionSummary,
)

VALID_ALERT_STATUSES = {
    "OPEN",
    "UNDER_REVIEW",
    "CONFIRMED_FRAUD",
    "FALSE_POSITIVE",
    "RESOLVED",
}


def _row_to_alert_summary(row: dict[str, Any]) -> AlertSummary:
    return AlertSummary(
        alert_id=row["alert_id"],
        transaction_id=row["transaction_id"],
        customer_id=row["customer_id"],
        fraud_probability=float(row["fraud_probability"]),
        risk_level=row.get("risk_level"),
        reason_codes=row.get("reason_codes") or [],
        status=row["status"],
        amount=float(row["amount"]) if row.get("amount") is not None else None,
        category=row.get("category"),
        source=row.get("source"),
        event_time=row.get("event_time"),
        created_at=row["created_at"],
    )


def _row_to_transaction(row: dict[str, Any]) -> TransactionSummary:
    return TransactionSummary(
        transaction_id=row["transaction_id"],
        customer_id=row["customer_id"],
        event_time=row["event_time"],
        amount=float(row["amount"]),
        category=row.get("category"),
        source=row["source"],
        fraud_probability=float(row["fraud_probability"]),
        fraud_prediction=bool(row["fraud_prediction"]),
        risk_level=row.get("risk_level"),
        model_version=row.get("model_version"),
        reason_codes=row.get("reason_codes") or [],
    )


class AlertService:
    def list_alerts(
        self,
        status: str | None = None,
        customer_id: str | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[AlertSummary]:
        query = """
            SELECT
                a.alert_id,
                a.transaction_id,
                a.customer_id,
                a.fraud_probability,
                a.risk_level,
                a.reason_codes,
                a.status,
                a.created_at,
                t.amount,
                t.category,
                t.source,
                t.event_time
            FROM fraud_alerts a
            JOIN transactions t ON t.transaction_id = a.transaction_id
            WHERE 1=1
        """
        params: list[Any] = []

        if status:
            query += " AND a.status = %s"
            params.append(status)
        if customer_id:
            query += " AND a.customer_id = %s"
            params.append(customer_id)
        if source:
            query += " AND t.source = %s"
            params.append(source)

        query += " ORDER BY a.created_at DESC LIMIT %s"
        params.append(limit)

        with get_connection(DATABASE_URL) as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()

        return [_row_to_alert_summary(row) for row in rows]

    def get_alert(self, alert_id: int) -> AlertDetail:
        with get_connection(DATABASE_URL) as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT
                        a.alert_id,
                        a.transaction_id,
                        a.customer_id,
                        a.fraud_probability,
                        a.risk_level,
                        a.reason_codes,
                        a.status,
                        a.created_at,
                        t.amount,
                        t.category,
                        t.event_time,
                        t.model_version,
                        t.streaming_features
                    FROM fraud_alerts a
                    JOIN transactions t ON t.transaction_id = a.transaction_id
                    WHERE a.alert_id = %s
                    """,
                    (alert_id,),
                )
                row = cursor.fetchone()
                if not row:
                    raise HTTPException(status_code=404, detail="Alert not found")

                cursor.execute(
                    """
                    SELECT review_id, alert_id, reviewer_name, review_status,
                           review_notes, reviewed_at
                    FROM fraud_reviews
                    WHERE alert_id = %s
                    ORDER BY reviewed_at DESC
                    """,
                    (alert_id,),
                )
                reviews = cursor.fetchall()

        detail = AlertDetail(**_row_to_alert_summary(row).model_dump())
        detail.model_version = row.get("model_version")
        detail.streaming_features = row.get("streaming_features")
        detail.reviews = [ReviewRecord(**review) for review in reviews]
        return detail

    def review_alert(self, alert_id: int, payload: ReviewRequest) -> AlertDetail:
        self._ensure_alert_exists(alert_id)
        review_status = payload.review_status or "UNDER_REVIEW"
        alert_status = review_status if review_status in VALID_ALERT_STATUSES else "UNDER_REVIEW"

        with get_connection(DATABASE_URL) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE fraud_alerts
                    SET status = %s, updated_at = NOW()
                    WHERE alert_id = %s
                    """,
                    (alert_status, alert_id),
                )
                cursor.execute(
                    """
                    INSERT INTO fraud_reviews (
                        alert_id, reviewer_name, review_status, review_notes
                    )
                    VALUES (%s, %s, %s, %s)
                    """,
                    (alert_id, payload.reviewer_name, review_status, payload.review_notes),
                )

        return self.get_alert(alert_id)

    def resolve_alert(self, alert_id: int, payload: ResolveRequest) -> AlertDetail:
        if payload.status not in VALID_ALERT_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid alert status")

        self._ensure_alert_exists(alert_id)

        with get_connection(DATABASE_URL) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE fraud_alerts
                    SET status = %s, updated_at = NOW()
                    WHERE alert_id = %s
                    """,
                    (payload.status, alert_id),
                )
                cursor.execute(
                    """
                    INSERT INTO fraud_reviews (
                        alert_id, reviewer_name, review_status, review_notes
                    )
                    VALUES (%s, %s, %s, %s)
                    """,
                    (alert_id, payload.reviewer_name, payload.status, payload.review_notes),
                )

        cache = RedisCache(REDIS_URL)
        metrics = self._refresh_dashboard_metrics()
        cache.update_dashboard_metrics(metrics)
        return self.get_alert(alert_id)

    @staticmethod
    def _ensure_alert_exists(alert_id: int) -> None:
        with get_connection(DATABASE_URL) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM fraud_alerts WHERE alert_id = %s",
                    (alert_id,),
                )
                if cursor.fetchone() is None:
                    raise HTTPException(status_code=404, detail="Alert not found")

    @staticmethod
    def _refresh_dashboard_metrics() -> dict[str, int | float]:
        with get_connection(DATABASE_URL) as connection:
            return fetch_dashboard_counts(connection)


class TransactionService:
    def list_transactions(
        self,
        customer_id: str | None = None,
        fraud_prediction: bool | None = None,
        category: str | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[TransactionSummary]:
        query = """
            SELECT transaction_id, customer_id, event_time, amount, category, source,
                   fraud_probability, fraud_prediction, risk_level, model_version,
                   reason_codes
            FROM transactions
            WHERE 1=1
        """
        params: list[Any] = []

        if customer_id:
            query += " AND customer_id = %s"
            params.append(customer_id)
        if fraud_prediction is not None:
            query += " AND fraud_prediction = %s"
            params.append(fraud_prediction)
        if category:
            query += " AND category = %s"
            params.append(category)
        if source:
            query += " AND source = %s"
            params.append(source)

        query += " ORDER BY event_time DESC LIMIT %s"
        params.append(limit)

        with get_connection(DATABASE_URL) as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()

        return [_row_to_transaction(row) for row in rows]

    def get_transaction(self, transaction_id: str) -> TransactionSummary:
        with get_connection(DATABASE_URL) as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT transaction_id, customer_id, event_time, amount, category,
                           source, fraud_probability, fraud_prediction, risk_level,
                           model_version, reason_codes
                    FROM transactions
                    WHERE transaction_id = %s
                    """,
                    (transaction_id,),
                )
                row = cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return _row_to_transaction(row)


class CustomerService:
    def __init__(self) -> None:
        self.redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

    def get_risk_profile(self, customer_id: str) -> CustomerRiskProfile:
        cached = self.redis_client.get(f"customer:{customer_id}:risk_profile")
        recent_raw = self.redis_client.lrange(
            f"customer:{customer_id}:recent_transactions",
            0,
            19,
        )
        recent_transactions = [json.loads(item) for item in recent_raw]

        if cached:
            profile = json.loads(cached)
            return CustomerRiskProfile(
                customer_id=customer_id,
                latest_fraud_probability=profile.get("latest_fraud_probability"),
                latest_risk_level=profile.get("latest_risk_level"),
                latest_event_time=profile.get("latest_event_time"),
                latest_transaction_id=profile.get("latest_transaction_id"),
                transaction_velocity_5m=profile.get("transaction_velocity_5m"),
                recent_transactions=recent_transactions,
            )

        transactions = TransactionService().list_transactions(
            customer_id=customer_id,
            limit=1,
        )
        if not transactions:
            raise HTTPException(status_code=404, detail="Customer not found")

        latest = transactions[0]
        return CustomerRiskProfile(
            customer_id=customer_id,
            latest_fraud_probability=latest.fraud_probability,
            latest_risk_level=latest.risk_level,
            latest_event_time=latest.event_time.isoformat(),
            latest_transaction_id=latest.transaction_id,
            recent_transactions=recent_transactions,
        )

    def get_customer_transactions(self, customer_id: str, limit: int = 50) -> list[TransactionSummary]:
        return TransactionService().list_transactions(customer_id=customer_id, limit=limit)

    def get_customer_alerts(self, customer_id: str, limit: int = 50) -> list[AlertSummary]:
        return AlertService().list_alerts(customer_id=customer_id, limit=limit)


class DashboardService:
    def __init__(self) -> None:
        self.redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

    def get_metrics(self, source: str | None = None) -> DashboardMetrics:
        if source is None:
            cached = self.redis_client.get("dashboard:metrics")
            if cached:
                return DashboardMetrics(**json.loads(cached))

        with get_connection(DATABASE_URL) as connection:
            counts = fetch_dashboard_counts(connection, source=source)
        return DashboardMetrics(**counts)

    def get_recent_alerts(self, limit: int = 20) -> list[dict[str, Any]]:
        cached = self.redis_client.lrange("fraud:recent_alerts", 0, limit - 1)
        if cached:
            return [json.loads(item) for item in cached]
        return [alert.model_dump() for alert in AlertService().list_alerts(limit=limit)]

    def get_fraud_trend(self, days: int = 7) -> list[FraudTrendPoint]:
        with get_connection(DATABASE_URL) as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT DATE(created_at) AS bucket_date, COUNT(*) AS alert_count
                    FROM fraud_alerts
                    WHERE created_at >= NOW() - (%s || ' days')::interval
                    GROUP BY DATE(created_at)
                    ORDER BY bucket_date
                    """,
                    (str(days),),
                )
                rows = cursor.fetchall()

        return [
            FraudTrendPoint(
                bucket_date=str(row["bucket_date"]),
                alert_count=int(row["alert_count"]),
            )
            for row in rows
        ]

    def get_top_risky_customers(self, limit: int = 10) -> list[RiskyCustomer]:
        with get_connection(DATABASE_URL) as connection:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT customer_id,
                           COUNT(*) AS alert_count,
                           MAX(fraud_probability) AS max_fraud_probability
                    FROM fraud_alerts
                    GROUP BY customer_id
                    ORDER BY max_fraud_probability DESC, alert_count DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cursor.fetchall()

        return [
            RiskyCustomer(
                customer_id=row["customer_id"],
                alert_count=int(row["alert_count"]),
                max_fraud_probability=float(row["max_fraud_probability"]),
            )
            for row in rows
        ]
