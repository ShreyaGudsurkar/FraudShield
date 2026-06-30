
"""PaySim rule-based fraud scoring."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.config import (
    FLINK_AMOUNT_DEVIATION_USD,
    PAYSIM_HIGH_RISK_TYPES,
    PAYSIM_LARGE_AMOUNT,
    PAYSIM_RULE_THRESHOLD,
    PAYSIM_VELOCITY_LIMIT_1H,
)
from src.paysim.feature_state import PaySimStreamingFeatures

RULE_WEIGHTS = {
    "HIGH_RISK_TRANSACTION_TYPE": 0.35,
    "ORIGIN_BALANCE_DRAINED": 0.45,
    "BALANCE_MISMATCH": 0.40,
    "HIGH_TRANSACTION_VELOCITY": 0.25,
    "UNUSUAL_TRANSACTION_AMOUNT": 0.20,
    "LARGE_AMOUNT_DEVIATION": 0.20,
}


@dataclass
class PaySimRulePrediction:
    is_fraud: bool
    fraud_probability: float
    risk_level: str
    fraud_threshold: float


def _balance_mismatch(event: dict[str, Any]) -> bool:
    transaction_type = event["transaction_type"]
    if transaction_type not in PAYSIM_HIGH_RISK_TYPES | {"PAYMENT", "DEBIT"}:
        return False

    expected_change = float(event["oldbalance_orig"]) - float(event["newbalance_orig"])
    return abs(expected_change - float(event["amount"])) > 0.01


def evaluate_reason_codes(
    event: dict[str, Any],
    streaming_features: PaySimStreamingFeatures,
) -> list[str]:
    """Return PaySim-specific fraud reason codes."""
    reason_codes: list[str] = []
    transaction_type = event["transaction_type"]

    if transaction_type in PAYSIM_HIGH_RISK_TYPES:
        reason_codes.append("HIGH_RISK_TRANSACTION_TYPE")

    if (
        transaction_type in PAYSIM_HIGH_RISK_TYPES
        and float(event["oldbalance_orig"]) > 0
        and float(event["newbalance_orig"]) == 0.0
    ):
        reason_codes.append("ORIGIN_BALANCE_DRAINED")

    if _balance_mismatch(event):
        reason_codes.append("BALANCE_MISMATCH")

    if streaming_features.transaction_count_1h >= PAYSIM_VELOCITY_LIMIT_1H:
        reason_codes.append("HIGH_TRANSACTION_VELOCITY")

    if float(event["amount"]) >= PAYSIM_LARGE_AMOUNT:
        reason_codes.append("UNUSUAL_TRANSACTION_AMOUNT")

    if abs(streaming_features.amount_deviation) >= FLINK_AMOUNT_DEVIATION_USD:
        reason_codes.append("LARGE_AMOUNT_DEVIATION")

    return reason_codes


def score_from_reason_codes(
    reason_codes: list[str],
    threshold: float = PAYSIM_RULE_THRESHOLD,
) -> PaySimRulePrediction:
    """Convert matched rules into a probability and binary alert decision."""
    probability = min(
        1.0,
        sum(RULE_WEIGHTS.get(code, 0.0) for code in reason_codes),
    )
    decision = probability >= threshold or "ORIGIN_BALANCE_DRAINED" in reason_codes

    if probability >= 0.85 or (
        decision and "ORIGIN_BALANCE_DRAINED" in reason_codes
    ):
        risk_level = "high"
    elif decision:
        risk_level = "medium"
    else:
        risk_level = "low"

    return PaySimRulePrediction(
        is_fraud=decision,
        fraud_probability=round(probability, 6),
        risk_level=risk_level,
        fraud_threshold=threshold,
    )
