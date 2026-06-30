
"""Build scored Kafka payloads from model output."""

from __future__ import annotations

import json
from typing import Any

import joblib

from src.config import METADATA_PATH, MODEL_NAME, MODEL_VERSION
from src.flink.feature_state import StreamingFeatures


def load_model_version(metadata_path=METADATA_PATH) -> str:
    try:
        metadata = joblib.load(metadata_path)
    except FileNotFoundError:
        return f"{MODEL_NAME}-{MODEL_VERSION}"

    model_name = metadata.get("model_name", MODEL_NAME)
    model_version = metadata.get("model_version", MODEL_VERSION)
    return f"{model_name}-{model_version}"


def build_scored_event(
    event: dict[str, Any],
    prediction: Any,
    reason_codes: list[str],
    streaming_features: StreamingFeatures | dict[str, float | int],
    model_version: str,
) -> str:
    """Serialize a scored transaction event for Kafka."""
    feature_payload = (
        streaming_features.as_dict()
        if hasattr(streaming_features, "as_dict")
        else streaming_features
    )
    payload = {
        **event,
        "fraud_probability": prediction.fraud_probability,
        "fraud_prediction": prediction.is_fraud,
        "risk_level": prediction.risk_level,
        "fraud_threshold": prediction.fraud_threshold,
        "reason_codes": reason_codes,
        "streaming_features": feature_payload,
        "model_version": model_version,
    }
    return json.dumps(payload)


def build_alert_event(scored_payload_json: str) -> str:
    """Alerts reuse the scored payload for downstream persistence."""
    return scored_payload_json
