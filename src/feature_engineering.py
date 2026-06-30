
"""Fraud feature engineering for training and inference."""

from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np
import pandas as pd

from .config import (
    AMOUNT_COLUMN,
    CARD_COLUMN,
    CATEGORICAL_COLUMNS,
    DROP_COLUMNS,
    TARGET_COLUMN,
    TIMESTAMP_COLUMN,
)


def load_raw_data(csv_path: str | pd.io.common.FilePath) -> pd.DataFrame:
    """Load a source CSV and normalize the raw columns used by the pipeline."""
    df = pd.read_csv(csv_path)

    # Kaggle exports often include the original dataframe index.
    df = df.drop(columns=["Unnamed: 0"], errors="ignore")

    if TIMESTAMP_COLUMN not in df.columns:
        raise ValueError(f"Missing required column: {TIMESTAMP_COLUMN}")
    if "dob" not in df.columns:
        raise ValueError("Missing required column: dob")

    df[TIMESTAMP_COLUMN] = pd.to_datetime(df[TIMESTAMP_COLUMN], errors="raise")
    df["dob"] = pd.to_datetime(df["dob"], errors="raise")

    # Use a generated value when a UI/API caller does not supply unix_time.
    if "unix_time" not in df.columns:
        df["unix_time"] = (df[TIMESTAMP_COLUMN].astype("int64") // 10**9).astype("int64")

    return df


def haversine_distance_km(
    lat1: pd.Series | float,
    lon1: pd.Series | float,
    lat2: pd.Series | float,
    lon2: pd.Series | float,
) -> pd.Series | float:
    """Return great-circle distance in kilometers."""
    earth_radius_km = 6371.0

    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)

    a = (
        np.sin(dlat / 2) ** 2
        + np.cos(np.radians(lat1))
        * np.cos(np.radians(lat2))
        * np.sin(dlon / 2) ** 2
    )
    return 2 * earth_radius_km * np.arcsin(np.sqrt(a))


def add_historical_features(
    df: pd.DataFrame,
    amount_fallback: float,
) -> pd.DataFrame:
    """
    Add model features to raw transactions.

    The dataframe is sorted by card and timestamp before history calculations.
    `shift()` ensures a row only uses transactions that happened before it.
    """
    required_columns = {
        CARD_COLUMN,
        TIMESTAMP_COLUMN,
        AMOUNT_COLUMN,
        "dob",
        "lat",
        "long",
        "merch_lat",
        "merch_long",
    }
    missing = required_columns.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required columns for feature engineering: {sorted(missing)}")

    result = df.sort_values([CARD_COLUMN, TIMESTAMP_COLUMN]).copy()

    # Transaction velocity: gap from this card's previous transaction.
    result["prev_time"] = result.groupby(CARD_COLUMN)[TIMESTAMP_COLUMN].shift(1)
    result["time_diff"] = (
        result[TIMESTAMP_COLUMN] - result["prev_time"]
    ).dt.total_seconds()
    result["time_diff"] = result["time_diff"].fillna(0.0)

    # Spending behavior. All values are based only on prior transactions.
    result["prior_transaction_count"] = result.groupby(CARD_COLUMN).cumcount()
    result["prior_total_amt"] = result.groupby(CARD_COLUMN)[AMOUNT_COLUMN].transform(
        lambda amounts: amounts.cumsum().shift(1)
    )

    result["avg_amt_per_card"] = (
        result["prior_total_amt"]
        / result["prior_transaction_count"].replace(0, np.nan)
    )
    result["avg_amt_per_card"] = result["avg_amt_per_card"].fillna(float(amount_fallback))
    result["amt_deviation"] = result[AMOUNT_COLUMN] - result["avg_amt_per_card"]

    # Timestamp and location features.
    result["hour"] = result[TIMESTAMP_COLUMN].dt.hour
    result["day_of_week"] = result[TIMESTAMP_COLUMN].dt.dayofweek
    result["age"] = (
        (result[TIMESTAMP_COLUMN] - result["dob"]).dt.days // 365
    ).clip(lower=0)

    result["distance"] = haversine_distance_km(
        result["lat"],
        result["long"],
        result["merch_lat"],
        result["merch_long"],
    )

    return result


def chronological_split(
    raw_df: pd.DataFrame,
    validation_fraction: float = 0.20,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    """Split chronologically to simulate training on past events and scoring future events."""
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction must be between 0 and 1.")

    ordered = raw_df.sort_values(TIMESTAMP_COLUMN).copy()
    split_index = int(len(ordered) * (1 - validation_fraction))
    train_df = ordered.iloc[:split_index].copy()
    validation_df = ordered.iloc[split_index:].copy()
    cutoff_time = train_df[TIMESTAMP_COLUMN].max()

    return train_df, validation_df, cutoff_time


def prepare_train_validation_features(
    raw_df: pd.DataFrame,
    validation_fraction: float = 0.20,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp, float]:
    """Build chronological train/validation feature dataframes."""
    train_raw, validation_raw, cutoff_time = chronological_split(
        raw_df, validation_fraction
    )
    training_amount_median = float(train_raw[AMOUNT_COLUMN].median())

    # Combine to retain previous-history context for validation, then restrict
    # each final partition by timestamp. Feature calculations use only prior rows per card.
    combined = pd.concat([train_raw, validation_raw], axis=0, ignore_index=True)
    featured = add_historical_features(combined, training_amount_median)

    final_train = featured[featured[TIMESTAMP_COLUMN] <= cutoff_time].copy()
    final_validation = featured[featured[TIMESTAMP_COLUMN] > cutoff_time].copy()

    return final_train, final_validation, cutoff_time, training_amount_median


def build_feature_matrix(
    df: pd.DataFrame,
    feature_columns: Sequence[str] | None = None,
) -> pd.DataFrame:
    """
    Remove non-model columns, one-hot encode low-cardinality columns, and align
    to the feature schema used during training.
    """
    matrix = df.drop(columns=DROP_COLUMNS, errors="ignore").copy()

    missing_categories = [c for c in CATEGORICAL_COLUMNS if c not in matrix.columns]
    if missing_categories:
        raise ValueError(
            f"Missing categorical columns required for encoding: {missing_categories}"
        )

    matrix = pd.get_dummies(
        matrix,
        columns=CATEGORICAL_COLUMNS,
        drop_first=True,
        dtype=int,
    )

    # Model libraries accept bool, but standardizing to numeric keeps the
    # inference payload predictable.
    bool_columns = matrix.select_dtypes(include=["bool"]).columns
    if len(bool_columns) > 0:
        matrix[bool_columns] = matrix[bool_columns].astype(int)

    if feature_columns is not None:
        matrix = matrix.reindex(columns=list(feature_columns), fill_value=0)

    non_numeric = matrix.select_dtypes(include=["object", "datetime64"]).columns.tolist()
    if non_numeric:
        raise ValueError(
            f"Model matrix still contains non-numeric columns: {non_numeric}"
        )

    return matrix


def build_training_matrices(
    final_train_df: pd.DataFrame,
    final_validation_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Create aligned train/validation feature matrices and target vectors."""
    if TARGET_COLUMN not in final_train_df or TARGET_COLUMN not in final_validation_df:
        raise ValueError(f"Target column '{TARGET_COLUMN}' is required for training.")

    x_train = build_feature_matrix(final_train_df)
    x_validation = build_feature_matrix(
        final_validation_df,
        feature_columns=x_train.columns,
    )

    y_train = final_train_df[TARGET_COLUMN].astype(int).copy()
    y_validation = final_validation_df[TARGET_COLUMN].astype(int).copy()

    return x_train, x_validation, y_train, y_validation


def prepare_single_transaction(
    transaction: dict,
    feature_columns: Sequence[str],
    amount_fallback: float,
    card_history: Iterable[dict] | None = None,
) -> pd.DataFrame:
    """
    Convert one incoming transaction into the exact feature vector expected by
    the saved model.

    `card_history` must contain only transactions that occurred earlier than
    the incoming transaction. In production it will come from PostgreSQL/
    DynamoDB; for initial demos it may be empty.
    """
    history_rows = list(card_history or [])
    candidate = pd.DataFrame(history_rows + [transaction])

    candidate = candidate.drop(columns=["Unnamed: 0"], errors="ignore")
    candidate[TIMESTAMP_COLUMN] = pd.to_datetime(candidate[TIMESTAMP_COLUMN], errors="raise")
    candidate["dob"] = pd.to_datetime(candidate["dob"], errors="raise")

    # Fail early when manual UI input omitted a required column.
    needed = {
        CARD_COLUMN,
        TIMESTAMP_COLUMN,
        AMOUNT_COLUMN,
        "category",
        "gender",
        "state",
        "dob",
        "lat",
        "long",
        "merch_lat",
        "merch_long",
    }
    missing = needed.difference(candidate.columns)
    if missing:
        raise ValueError(f"Incoming transaction is missing: {sorted(missing)}")

    if "unix_time" not in candidate.columns:
        candidate["unix_time"] = (
            candidate[TIMESTAMP_COLUMN].astype("int64") // 10**9
        ).astype("int64")

    featured = add_historical_features(candidate, amount_fallback)

    # The final row is the incoming transaction after it has used only earlier
    # transactions from the supplied history.
    incoming_features = featured.tail(1)
    return build_feature_matrix(incoming_features, feature_columns=feature_columns)
