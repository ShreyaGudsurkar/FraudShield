
"""Parse and validate Kafka JSON events for the Flink job."""

from __future__ import annotations

import json
from typing import Any

from src.producer.schemas import validate_event


def parse_event(raw_message: str) -> dict[str, Any]:
    """Parse a Kafka JSON payload into a transaction event dictionary."""
    try:
        payload = json.loads(raw_message)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON event: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("Transaction event must be a JSON object.")

    validate_event(payload)
    return payload


def build_dead_letter_record(raw_message: str, error: Exception) -> str:
    """Wrap invalid events for the dead-letter topic."""
    return json.dumps(
        {
            "error": str(error),
            "payload": raw_message,
        }
    )
