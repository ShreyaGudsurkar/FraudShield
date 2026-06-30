
"""Kafka event schemas."""

from __future__ import annotations

SUPPORTED_SOURCES = {"credit_card", "paysim"}

CREDIT_CARD_REQUIRED_FIELDS = [
    "event_id",
    "source",
    "event_time",
    "customer_id",
    "transaction_type",
    "category",
    "amount",
    "origin_lat",
    "origin_lon",
    "merchant_lat",
    "merchant_lon",
    "state",
    "gender",
]

PAYSIM_REQUIRED_FIELDS = [
    "event_id",
    "source",
    "event_time",
    "customer_id",
    "transaction_type",
    "category",
    "amount",
    "counterparty_id",
    "oldbalance_orig",
    "newbalance_orig",
    "oldbalance_dest",
    "newbalance_dest",
    "step",
]

CREDIT_CARD_OPTIONAL_FIELDS = [
    "dob",
    "city_pop",
    "unix_time",
    "ground_truth_fraud",
]

PAYSIM_OPTIONAL_FIELDS = [
    "ground_truth_fraud",
    "is_flagged_fraud",
]

# Backward-compatible alias used by older imports.
REQUIRED_EVENT_FIELDS = CREDIT_CARD_REQUIRED_FIELDS
OPTIONAL_EVENT_FIELDS = CREDIT_CARD_OPTIONAL_FIELDS


def _validate_amount(event: dict) -> None:
    if float(event["amount"]) < 0:
        raise ValueError("Transaction amount must be non-negative.")


def validate_credit_card_event(event: dict) -> None:
    missing = [field for field in CREDIT_CARD_REQUIRED_FIELDS if field not in event]
    if missing:
        raise ValueError(f"Credit-card event missing required fields: {missing}")
    if event["source"] != "credit_card":
        raise ValueError("Expected source 'credit_card'.")
    _validate_amount(event)


def validate_paysim_event(event: dict) -> None:
    missing = [field for field in PAYSIM_REQUIRED_FIELDS if field not in event]
    if missing:
        raise ValueError(f"PaySim event missing required fields: {missing}")
    if event["source"] != "paysim":
        raise ValueError("Expected source 'paysim'.")
    _validate_amount(event)


def validate_event(event: dict) -> None:
    """Raise ValueError when a transaction event is missing required fields."""
    source = event.get("source")
    if source not in SUPPORTED_SOURCES:
        raise ValueError(
            f"Unsupported event source '{source}'. Expected one of {sorted(SUPPORTED_SOURCES)}."
        )

    if source == "credit_card":
        validate_credit_card_event(event)
    else:
        validate_paysim_event(event)
