
"""Replay PaySim CSV rows to Kafka."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from ..config import (
    KAFKA_BOOTSTRAP_SERVERS,
    KAFKA_TOPIC_RAW,
    PAYSIM_DATA_PATH,
    PAYSIM_DEFAULT_CHUNK_SIZE,
    PAYSIM_SAMPLE_DATA_PATH,
)
from .paysim_event_mapper import csv_row_to_event
from .transaction_producer import SPEED_DELAYS_SECONDS, publish_events


def iter_paysim_events(
    csv_path: Path | str,
    *,
    limit: int | None = None,
    chunk_size: int = PAYSIM_DEFAULT_CHUNK_SIZE,
) -> Iterator[dict]:
    """
    Stream PaySim rows as Kafka events without loading the full CSV into memory.
    """
    csv_path = Path(csv_path)
    published = 0
    row_offset = 0

    for chunk in pd.read_csv(csv_path, chunksize=chunk_size):
        for _, row in chunk.iterrows():
            if limit is not None and published >= limit:
                return

            yield csv_row_to_event(row, row_index=row_offset)
            row_offset += 1
            published += 1


def count_csv_rows(csv_path: Path | str) -> int:
    """Count data rows in a CSV without loading it fully."""
    with Path(csv_path).open("r", encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Replay PaySim CSV transactions to Kafka."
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
        default=str(PAYSIM_SAMPLE_DATA_PATH),
        help="PaySim CSV file to replay (defaults to paysim_sample.csv).",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Replay the full data/paysim.csv dataset (~6.36M rows).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional number of rows to publish (useful for smoke tests).",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=PAYSIM_DEFAULT_CHUNK_SIZE,
        help="CSV rows read per chunk when streaming from disk.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    delay_seconds = SPEED_DELAYS_SECONDS[args.speed]
    csv_path = PAYSIM_DATA_PATH if args.full else Path(args.csv_path)
    high_throughput = args.full or args.speed == "batch"

    if not csv_path.exists():
        print(f"PaySim CSV not found: {csv_path}", file=sys.stderr)
        return 1

    total_rows = count_csv_rows(csv_path) if args.limit is None else args.limit
    print(
        f"Publishing up to {total_rows:,} PaySim events from {csv_path.name} "
        f"to topic '{args.topic}' at speed '{args.speed}' "
        f"({delay_seconds}s between events)..."
    )

    published = publish_events(
        iter_paysim_events(
            csv_path,
            limit=args.limit,
            chunk_size=args.chunk_size,
        ),
        bootstrap_servers=args.bootstrap_servers,
        topic=args.topic,
        delay_seconds=delay_seconds,
        high_throughput=high_throughput,
        progress_interval=100_000 if high_throughput else 0,
    )
    print(f"Published {published:,} PaySim events to {args.bootstrap_servers}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
