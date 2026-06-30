
"""Kafka → PostgreSQL/Redis persistence consumer."""

from __future__ import annotations

import json
import logging
import signal
import sys
from typing import Any

from kafka import KafkaConsumer
from kafka.errors import KafkaError

from ..config import (
    DATABASE_URL,
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_CONSUMER_GROUP_PERSISTENCE,
    KAFKA_TOPIC_ALERTS,
    KAFKA_TOPIC_SCORED,
    REDIS_URL,
)
from .db import fetch_dashboard_counts, get_connection, insert_alert, upsert_transaction
from .redis_cache import RedisCache

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
LOGGER = logging.getLogger(__name__)


class AlertConsumer:
    """Consume scored transactions and alerts, then persist them."""

    def __init__(
        self,
        bootstrap_servers: str = KAFKA_BOOTSTRAP_SERVERS,
        database_url: str = DATABASE_URL,
        redis_url: str = REDIS_URL,
    ) -> None:
        self.database_url = database_url
        self.cache = RedisCache(redis_url=redis_url)
        self.consumer = KafkaConsumer(
            KAFKA_TOPIC_SCORED,
            KAFKA_TOPIC_ALERTS,
            bootstrap_servers=bootstrap_servers,
            group_id=KAFKA_CONSUMER_GROUP_PERSISTENCE,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            value_deserializer=lambda payload: json.loads(payload.decode("utf-8")),
        )
        self._running = True

    def stop(self) -> None:
        self._running = False
        self.consumer.close()

    @staticmethod
    def _validate_scored_event(event: dict[str, Any]) -> None:
        required = [
            "event_id",
            "customer_id",
            "event_time",
            "amount",
            "fraud_probability",
            "fraud_prediction",
        ]
        missing = [field for field in required if field not in event]
        if missing:
            raise ValueError(f"Scored event missing fields: {missing}")

    def _handle_scored_event(self, event: dict[str, Any]) -> None:
        self._validate_scored_event(event)

        with get_connection(self.database_url) as connection:
            upsert_transaction(connection, event)
            metrics = fetch_dashboard_counts(connection)

        self.cache.update_transaction(event)
        self.cache.update_dashboard_metrics(metrics)
        LOGGER.info(
            "Persisted transaction %s (fraud_probability=%.4f)",
            event["event_id"],
            float(event["fraud_probability"]),
        )

    def _handle_alert_event(self, event: dict[str, Any]) -> None:
        self._validate_scored_event(event)

        with get_connection(self.database_url) as connection:
            alert_id = insert_alert(connection, event)
            metrics = fetch_dashboard_counts(connection)

        self.cache.update_transaction(event)
        self.cache.update_alert(event, alert_id)
        self.cache.update_dashboard_metrics(metrics)
        LOGGER.info(
            "Persisted alert for transaction %s (alert_id=%s)",
            event["event_id"],
            alert_id,
        )

    def run(self) -> None:
        LOGGER.info(
            "Starting alert consumer on topics %s, %s",
            KAFKA_TOPIC_SCORED,
            KAFKA_TOPIC_ALERTS,
        )

        for message in self.consumer:
            if not self._running:
                break

            topic = message.topic
            event = message.value

            try:
                if topic == KAFKA_TOPIC_SCORED:
                    self._handle_scored_event(event)
                elif topic == KAFKA_TOPIC_ALERTS:
                    self._handle_alert_event(event)
            except Exception:
                LOGGER.exception("Failed to persist message from topic %s", topic)


def main() -> int:
    consumer = AlertConsumer()

    def shutdown(_signum, _frame) -> None:
        LOGGER.info("Shutting down alert consumer...")
        consumer.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        consumer.run()
    except KafkaError:
        LOGGER.exception("Kafka consumer failed")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
