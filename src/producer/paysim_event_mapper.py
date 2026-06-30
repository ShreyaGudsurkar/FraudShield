
"""Map PaySim CSV rows to canonical Kafka transaction events."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd

from ..config import (
    KAFKA_PAYSIM_SOURCE,
    PAYSIM_EPOCH_START,
    PAYSIM_STEP_COLUMN,
    PAYSIM_TARGET_COLUMN,
)
from .schemas import validate_event


def _step_to_event_time(step: int) -> str:
    timestamp = PAYSIM_EPOCH_START + timedelta(hours=int(step))
    return timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def csv_row_to_event(row: pd.Series | dict, row_index: int | None = None) -> dict:
    """Convert one PaySim row into a Kafka event."""
    record = row.to_dict() if isinstance(row, pd.Series) else dict(row)

    customer_id = str(record["nameOrig"])
    step = int(record[PAYSIM_STEP_COLUMN])
    event_id = f"paysim_{step}_{customer_id}_{row_index}"

    transaction_type = str(record["type"])
    event = {
        "event_id": event_id,
        "source": KAFKA_PAYSIM_SOURCE,
        "event_time": _step_to_event_time(step),
        "customer_id": customer_id,
        "transaction_type": transaction_type,
        "category": transaction_type,
        "amount": round(float(record["amount"]), 2),
        "counterparty_id": str(record["nameDest"]),
        "oldbalance_orig": round(float(record["oldbalanceOrg"]), 2),
        "newbalance_orig": round(float(record["newbalanceOrig"]), 2),
        "oldbalance_dest": round(float(record["oldbalanceDest"]), 2),
        "newbalance_dest": round(float(record["newbalanceDest"]), 2),
        "step": step,
    }

    if PAYSIM_TARGET_COLUMN in record and pd.notna(record[PAYSIM_TARGET_COLUMN]):
        event["ground_truth_fraud"] = bool(int(record[PAYSIM_TARGET_COLUMN]))

    if "isFlaggedFraud" in record and pd.notna(record["isFlaggedFraud"]):
        event["is_flagged_fraud"] = bool(int(record["isFlaggedFraud"]))

    validate_event(event)
    return event
