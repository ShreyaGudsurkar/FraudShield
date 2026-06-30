
"""Redis cache updates for customer risk profiles and dashboard metrics."""

from __future__ import annotations

import json
from typing import Any

import redis

from ..config import (
    REDIS_RECENT_ALERTS_LIMIT,
    REDIS_RECENT_TRANSACTIONS_LIMIT,
    REDIS_URL,
)


class RedisCache:
    """Write-through cache for recent fraud activity."""

    def __init__(self, redis_url: str = REDIS_URL) -> None:
        self.client = redis.Redis.from_url(redis_url, decode_responses=True)

    @staticmethod
    def _risk_profile_key(customer_id: str) -> str:
        return f"customer:{customer_id}:risk_profile"

    @staticmethod
    def _recent_transactions_key(customer_id: str) -> str:
        return f"customer:{customer_id}:recent_transactions"

    @staticmethod
    def _recent_alerts_key() -> str:
        return "fraud:recent_alerts"

    @staticmethod
    def _dashboard_metrics_key() -> str:
        return "dashboard:metrics"

    def update_transaction(self, event: dict[str, Any]) -> None:
        customer_id = str(event["customer_id"])
        summary = {
            "transaction_id": event["event_id"],
            "event_time": event["event_time"],
            "amount": float(event["amount"]),
            "category": event.get("category"),
            "fraud_probability": float(event["fraud_probability"]),
            "fraud_prediction": bool(event["fraud_prediction"]),
            "risk_level": event.get("risk_level"),
        }

        risk_profile = {
            "customer_id": customer_id,
            "latest_fraud_probability": float(event["fraud_probability"]),
            "latest_risk_level": event.get("risk_level"),
            "latest_event_time": event["event_time"],
            "latest_transaction_id": event["event_id"],
            "transaction_velocity_5m": event.get("streaming_features", {}).get(
                "transaction_count_5m", 0
            ),
        }

        pipe = self.client.pipeline()
        pipe.set(self._risk_profile_key(customer_id), json.dumps(risk_profile))
        pipe.lpush(self._recent_transactions_key(customer_id), json.dumps(summary))
        pipe.ltrim(
            self._recent_transactions_key(customer_id),
            0,
            REDIS_RECENT_TRANSACTIONS_LIMIT - 1,
        )
        pipe.execute()

    def update_alert(self, event: dict[str, Any], alert_id: int | None) -> None:
        alert_payload = {
            "alert_id": alert_id,
            "transaction_id": event["event_id"],
            "customer_id": str(event["customer_id"]),
            "event_time": event["event_time"],
            "amount": float(event["amount"]),
            "fraud_probability": float(event["fraud_probability"]),
            "risk_level": event.get("risk_level"),
            "reason_codes": event.get("reason_codes", []),
            "status": "OPEN",
        }

        pipe = self.client.pipeline()
        pipe.lpush(self._recent_alerts_key(), json.dumps(alert_payload))
        pipe.ltrim(self._recent_alerts_key(), 0, REDIS_RECENT_ALERTS_LIMIT - 1)
        pipe.execute()

    def update_dashboard_metrics(self, metrics: dict[str, int | float]) -> None:
        self.client.set(self._dashboard_metrics_key(), json.dumps(metrics))
