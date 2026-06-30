
"""Replay credit-card test CSV rows to Kafka."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Iterable

import pandas as pd
from kafka import KafkaProducer
from kafka.errors import KafkaConnectionError

from ..config import (
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_TOPIC_RAW,
    TEST_DATA_PATH,
    TIMESTAMP_COLUMN,
)
from .event_mapper import csv_row_to_event

SPEED_DELAYS_SECONDS = {
    "slow": 1.0,
    "normal": 0.2,
    "fast": 0.05,
    "batch": 0.0,
}


def load_replay_rows(csv_path=TEST_DATA_PATH, limit: int | None = None) -> pd.DataFrame:
    """Load and sort replay transactions chronologically."""
    dataframe = pd.read_csv(csv_path)
    dataframe = dataframe.drop(columns=["Unnamed: 0"], errors="ignore")
    dataframe[TIMESTAMP_COLUMN] = pd.to_datetime(dataframe[TIMESTAMP_COLUMN], errors="raise")
    dataframe = dataframe.sort_values(TIMESTAMP_COLUMN).reset_index(drop=True)

    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be a positive integer.")
        dataframe = dataframe.head(limit).copy()

    return dataframe


def create_kafka_producer(
    bootstrap_servers: str,
    *,
    high_throughput: bool = False,
) -> KafkaProducer:
    """Create a Kafka producer configured for JSON transaction events."""
    config: dict = {
        "bootstrap_servers": bootstrap_servers,
        "key_serializer": lambda value: value.encode("utf-8"),
        "value_serializer": lambda value: json.dumps(value).encode("utf-8"),
        "acks": "all",
        "retries": 3,
    }
    if high_throughput:
        config.update(
            {
                "acks": 1,
                "linger_ms": 20,
                "batch_size": 32768,
                "compression_type": "gzip",
            }
        )
    return KafkaProducer(**config)


def publish_events(
    events: Iterable[dict],
    *,
    bootstrap_servers: str,
    topic: str,
    delay_seconds: float,
    high_throughput: bool = False,
    progress_interval: int = 0,
) -> int:
    """Publish events to Kafka, keyed by customer_id."""
    try:
        producer = create_kafka_producer(
            bootstrap_servers,
            high_throughput=high_throughput,
        )
    except KafkaConnectionError as exc:
        raise RuntimeError(
            f"Could not connect to Kafka at {bootstrap_servers}. "
            "Start services with: docker compose up -d"
        ) from exc

    published = 0
    try:
        for event in events:
            producer.send(
                topic,
                key=event["customer_id"],
                value=event,
            )
            published += 1

            if progress_interval and published % progress_interval == 0:
                print(f"Published {published:,} events...", flush=True)

            if delay_seconds > 0:
                time.sleep(delay_seconds)

        producer.flush()
    finally:
        producer.close()

    return published


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Replay fraudTest.csv transactions to Kafka."
    )
    parser.add_argument(
        "--speed",
        choices=sorted(SPEED_DELAYS_SECONDS),
        default="normal",
        help="Replay speed preset.",
    )
    parser.add_argument(
        "--bootstrap-servers",
        default=KAFKA_BOOTSTRAP_SERVERS,
        help="Kafka bootstrap servers.",
    )
    parser.add_argument(
        "--topic",
        default=KAFKA_TOPIC_RAW,
        help="Kafka topic for raw transaction events.",
    )
    parser.add_argument(
        "--csv-path",
        default=str(TEST_DATA_PATH),
        help="CSV file to replay.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional number of rows to publish (useful for smoke tests).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    delay_seconds = SPEED_DELAYS_SECONDS[args.speed]

    dataframe = load_replay_rows(args.csv_path, limit=args.limit)
    events = [
        csv_row_to_event(row, row_index=index)
        for index, row in dataframe.iterrows()
    ]

    print(
        f"Publishing {len(events)} events to topic '{args.topic}' "
        f"at speed '{args.speed}' ({delay_seconds}s between events)..."
    )
    published = publish_events(
        events,
        bootstrap_servers=args.bootstrap_servers,
        topic=args.topic,
        delay_seconds=delay_seconds,
    )
    print(f"Published {published} events to {args.bootstrap_servers}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
