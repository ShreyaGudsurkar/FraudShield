
"""Load saved model artifacts and score transactions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import joblib

from .config import (
    DEFAULT_FRAUD_THRESHOLD,
    FEATURE_COLUMNS_PATH,
    METADATA_PATH,
    MODEL_PATH,
    TRAINING_MEDIAN_PATH,
)
from .feature_engineering import prepare_single_transaction


@dataclass
class FraudPrediction:
    """Prediction returned by the model-scoring layer."""

    is_fraud: bool
    fraud_probability: float
    risk_level: str
    fraud_threshold: float


class FraudScorer:
    """Loads model artifacts once and scores incoming transaction events."""

    def __init__(
        self,
        model_path=MODEL_PATH,
        feature_columns_path=FEATURE_COLUMNS_PATH,
        training_median_path=TRAINING_MEDIAN_PATH,
        metadata_path=METADATA_PATH,
    ) -> None:
        self.model = joblib.load(model_path)
        self.feature_columns: list[str] = joblib.load(feature_columns_path)
        self.amount_fallback: float = float(joblib.load(training_median_path))
        self.fraud_threshold = self._load_fraud_threshold(metadata_path)

    @staticmethod
    def _load_fraud_threshold(metadata_path) -> float:
        try:
            metadata = joblib.load(metadata_path)
        except FileNotFoundError:
            return DEFAULT_FRAUD_THRESHOLD

        threshold = metadata.get("fraud_threshold")
        if threshold is None:
            return DEFAULT_FRAUD_THRESHOLD
        return float(threshold)

    def _risk_level(self, probability: float) -> str:
        if probability >= 0.85:
            return "high"
        if probability >= self.fraud_threshold:
            return "medium"
        return "low"

    def score(
        self,
        transaction: dict,
        card_history: Iterable[dict] | None = None,
    ) -> FraudPrediction:
        """Return fraud probability, binary decision, and a dashboard-friendly risk level."""
        model_input = prepare_single_transaction(
            transaction=transaction,
            feature_columns=self.feature_columns,
            amount_fallback=self.amount_fallback,
            card_history=card_history,
        )

        probability = float(self.model.predict_proba(model_input)[0, 1])
        decision = probability >= self.fraud_threshold

        return FraudPrediction(
            is_fraud=decision,
            fraud_probability=round(probability, 6),
            risk_level=self._risk_level(probability),
            fraud_threshold=self.fraud_threshold,
        )


if __name__ == "__main__":
    # Manual smoke test. Replace with a row from test.csv if needed.
    example_transaction = {
        "trans_date_trans_time": "2020-06-21 12:00:00",
        "cc_num": 60416207185,
        "category": "grocery_pos",
        "amt": 105.20,
        "gender": "F",
        "state": "WA",
        "dob": "1986-01-15",
        "lat": 47.6062,
        "long": -122.3321,
        "city_pop": 750000,
        "merch_lat": 47.5000,
        "merch_long": -122.0000,
        "unix_time": 1592740800,
    }

    scorer = FraudScorer()
    print(scorer.score(example_transaction))
