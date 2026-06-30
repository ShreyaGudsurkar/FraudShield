
"""Rule-based fraud reason codes layered on top of model scoring."""

from __future__ import annotations

from typing import Any

from src.config import (
    FLINK_AMOUNT_DEVIATION_USD,
    FLINK_LARGE_AMOUNT_USD,
    FLINK_LONG_DISTANCE_KM,
    FLINK_VELOCITY_LIMIT_5M,
)
from src.inference import FraudPrediction
from src.flink.feature_state import StreamingFeatures


def evaluate_reason_codes(
    event: dict[str, Any],
    streaming_features: StreamingFeatures,
    prediction: FraudPrediction,
) -> list[str]:
    """Return human-readable reason codes for a scored transaction."""
    reason_codes: list[str] = []

    if streaming_features.transaction_count_5m >= FLINK_VELOCITY_LIMIT_5M:
        reason_codes.append("HIGH_TRANSACTION_VELOCITY")

    if float(event["amount"]) >= FLINK_LARGE_AMOUNT_USD:
        reason_codes.append("UNUSUAL_TRANSACTION_AMOUNT")

    if abs(streaming_features.amount_deviation) >= FLINK_AMOUNT_DEVIATION_USD:
        reason_codes.append("LARGE_AMOUNT_DEVIATION")

    if streaming_features.merchant_distance >= FLINK_LONG_DISTANCE_KM:
        reason_codes.append("LONG_DISTANCE_TRANSACTION")

    if prediction.fraud_probability >= prediction.fraud_threshold:
        reason_codes.append("MODEL_HIGH_RISK")

    return reason_codes
