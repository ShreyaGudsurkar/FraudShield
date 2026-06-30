
"""Map credit-card CSV rows to canonical Kafka transaction events."""

from __future__ import annotations

from typing import Any

import pandas as pd

from ..config import KAFKA_TRANSACTION_SOURCE, TIMESTAMP_COLUMN
from .schemas import validate_event


def _format_event_time(value: Any) -> str:
    timestamp = pd.to_datetime(value, errors="raise")
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def csv_row_to_event(row: pd.Series | dict, row_index: int | None = None) -> dict:
    """
    Convert one fraudTest/fraudTrain row into the common transaction event schema.

    Includes optional fields needed later by Flink scoring and offline evaluation.
    """
    record = row.to_dict() if isinstance(row, pd.Series) else dict(row)

    event_id = str(record.get("trans_num") or f"transaction_{row_index}")
    customer_id = str(int(record["cc_num"])) if pd.notna(record.get("cc_num")) else None
    if customer_id is None:
        raise ValueError("CSV row is missing cc_num.")

    event = {
        "event_id": event_id,
        "source": KAFKA_TRANSACTION_SOURCE,
        "event_time": _format_event_time(record[TIMESTAMP_COLUMN]),
        "customer_id": customer_id,
        "transaction_type": "purchase",
        "category": str(record["category"]),
        "amount": round(float(record["amt"]), 2),
        "origin_lat": float(record["lat"]),
        "origin_lon": float(record["long"]),
        "merchant_lat": float(record["merch_lat"]),
        "merchant_lon": float(record["merch_long"]),
        "state": str(record["state"]),
        "gender": str(record["gender"]),
        "dob": pd.to_datetime(record["dob"], errors="raise").strftime("%Y-%m-%d"),
        "city_pop": int(record["city_pop"]),
        "unix_time": int(record["unix_time"]),
    }

    if "is_fraud" in record and pd.notna(record["is_fraud"]):
        event["ground_truth_fraud"] = bool(int(record["is_fraud"]))

    validate_event(event)
    return event
