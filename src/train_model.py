
"""Train and save the XGBoost fraud model."""

from __future__ import annotations

import joblib
import numpy as np
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from xgboost import XGBClassifier

from .config import (
    DEFAULT_VALIDATION_FRACTION,
    FEATURE_COLUMNS_PATH,
    METADATA_PATH,
    MODEL_NAME,
    MODEL_PATH,
    MODELS_DIR,
    MODEL_VERSION,
    RANDOM_STATE,
    THRESHOLD_CANDIDATES,
    TRAIN_DATA_PATH,
    TRAINED_ON,
    TRAINING_MEDIAN_PATH,
)
from .feature_engineering import (
    build_training_matrices,
    load_raw_data,
    prepare_train_validation_features,
)


def evaluate_thresholds(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    candidates: list[float],
) -> list[dict[str, float]]:
    """Return precision, recall, and F1 for each candidate fraud threshold."""
    results: list[dict[str, float]] = []

    for threshold in candidates:
        predictions = probabilities >= threshold
        results.append(
            {
                "threshold": float(threshold),
                "precision_fraud": float(
                    precision_score(y_true, predictions, zero_division=0)
                ),
                "recall_fraud": float(recall_score(y_true, predictions, zero_division=0)),
                "f1_fraud": float(f1_score(y_true, predictions, zero_division=0)),
            }
        )

    return results


def select_fraud_threshold(threshold_metrics: list[dict[str, float]]) -> float:
    """Pick the threshold with the highest validation F1 score."""
    best = max(threshold_metrics, key=lambda row: row["f1_fraud"])
    return float(best["threshold"])


def metrics_at_threshold(
    y_true: np.ndarray,
    probabilities: np.ndarray,
    threshold: float,
) -> dict[str, float]:
    """Return fraud metrics for a single decision threshold."""
    predictions = probabilities >= threshold
    return {
        "precision_fraud": float(precision_score(y_true, predictions, zero_division=0)),
        "recall_fraud": float(recall_score(y_true, predictions, zero_division=0)),
        "f1_fraud": float(f1_score(y_true, predictions, zero_division=0)),
        "fraud_threshold": float(threshold),
    }


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    raw_df = load_raw_data(TRAIN_DATA_PATH)
    train_df, validation_df, cutoff_time, training_median = (
        prepare_train_validation_features(
            raw_df,
            validation_fraction=DEFAULT_VALIDATION_FRACTION,
        )
    )

    x_train, x_validation, y_train, y_validation = build_training_matrices(
        train_df,
        validation_df,
    )
    feature_columns = x_train.columns.tolist()

    scale_pos_weight = float((y_train == 0).sum() / (y_train == 1).sum())

    model = XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        eval_metric="logloss",
    )
    model.fit(x_train, y_train)

    probabilities = model.predict_proba(x_validation)[:, 1]
    y_validation_array = y_validation.to_numpy()

    pr_auc = float(average_precision_score(y_validation_array, probabilities))
    threshold_metrics = evaluate_thresholds(
        y_validation_array,
        probabilities,
        THRESHOLD_CANDIDATES,
    )
    fraud_threshold = select_fraud_threshold(threshold_metrics)
    selected_metrics = metrics_at_threshold(
        y_validation_array,
        probabilities,
        fraud_threshold,
    )
    predictions = probabilities >= fraud_threshold

    print("Threshold sweep:")
    for row in threshold_metrics:
        marker = " <-- selected" if row["threshold"] == fraud_threshold else ""
        print(
            f"  threshold={row['threshold']:.2f} "
            f"precision={row['precision_fraud']:.4f} "
            f"recall={row['recall_fraud']:.4f} "
            f"f1={row['f1_fraud']:.4f}{marker}"
        )

    print(f"\nSelected fraud threshold: {fraud_threshold:.2f}")
    print(f"Validation PR-AUC: {pr_auc:.4f}")
    print("\nConfusion matrix:")
    print(confusion_matrix(y_validation_array, predictions))
    print("\nClassification report:")
    print(classification_report(y_validation_array, predictions))

    metadata = {
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "trained_on": TRAINED_ON,
        "fraud_threshold": fraud_threshold,
        "features": feature_columns,
        "pr_auc": pr_auc,
        "threshold_sweep": threshold_metrics,
        "training_rows": int(len(x_train)),
        "validation_rows": int(len(x_validation)),
        "feature_count": int(len(feature_columns)),
        "time_cutoff": str(cutoff_time),
        "scale_pos_weight": scale_pos_weight,
        **selected_metrics,
    }

    joblib.dump(model, MODEL_PATH)
    joblib.dump(feature_columns, FEATURE_COLUMNS_PATH)
    joblib.dump(training_median, TRAINING_MEDIAN_PATH)
    joblib.dump(metadata, METADATA_PATH)

    print("\nSaved artifacts:")
    for path in [MODEL_PATH, FEATURE_COLUMNS_PATH, TRAINING_MEDIAN_PATH, METADATA_PATH]:
        print(f"- {path}")


if __name__ == "__main__":
    main()
