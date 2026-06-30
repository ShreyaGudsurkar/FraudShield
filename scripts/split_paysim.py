#!/usr/bin/env python3
"""Split PaySim CSV into chronological train/test files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (  # noqa: E402
    PAYSIM_DATA_PATH,
    PAYSIM_DEFAULT_SAMPLE_SIZE,
    PAYSIM_DEFAULT_TRAIN_FRACTION,
    PAYSIM_SAMPLE_DATA_PATH,
    PAYSIM_STEP_COLUMN,
    PAYSIM_TARGET_COLUMN,
    PAYSIM_TEST_DATA_PATH,
    PAYSIM_TRAIN_DATA_PATH,
)

REQUIRED_COLUMNS = {
    PAYSIM_STEP_COLUMN,
    "type",
    "amount",
    "nameOrig",
    "oldbalanceOrg",
    "newbalanceOrig",
    "nameDest",
    "oldbalanceDest",
    "newbalanceDest",
    PAYSIM_TARGET_COLUMN,
    "isFlaggedFraud",
}


def load_paysim(csv_path: Path) -> pd.DataFrame:
    """Load PaySim and sort chronologically by simulated hour."""
    dataframe = pd.read_csv(csv_path)
    missing = REQUIRED_COLUMNS.difference(dataframe.columns)
    if missing:
        raise ValueError(f"PaySim CSV missing columns: {sorted(missing)}")

    return dataframe.sort_values(
        [PAYSIM_STEP_COLUMN],
        kind="mergesort",
    ).reset_index(drop=True)


def split_by_step(
    dataframe: pd.DataFrame,
    train_fraction: float,
) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """
    Split by unique `step` values so training only sees earlier hours.

    Returns train/test dataframes and the last training step value.
    """
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between 0 and 1.")

    unique_steps = sorted(dataframe[PAYSIM_STEP_COLUMN].unique())
    split_index = int(len(unique_steps) * train_fraction)
    if split_index <= 0 or split_index >= len(unique_steps):
        raise ValueError(
            "train_fraction produces an empty train or test partition. "
            "Choose a value between 0 and 1."
        )

    train_steps = set(unique_steps[:split_index])
    last_train_step = unique_steps[split_index - 1]

    train_df = dataframe[dataframe[PAYSIM_STEP_COLUMN].isin(train_steps)].copy()
    test_df = dataframe[~dataframe[PAYSIM_STEP_COLUMN].isin(train_steps)].copy()
    return train_df, test_df, int(last_train_step)


def summarize_split(name: str, dataframe: pd.DataFrame) -> str:
    fraud_count = int(dataframe[PAYSIM_TARGET_COLUMN].sum())
    step_min = int(dataframe[PAYSIM_STEP_COLUMN].min())
    step_max = int(dataframe[PAYSIM_STEP_COLUMN].max())
    return (
        f"{name}: {len(dataframe):,} rows | steps {step_min}-{step_max} | "
        f"fraud {fraud_count:,} ({dataframe[PAYSIM_TARGET_COLUMN].mean():.4%})"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Split PaySim into chronological train/test CSV files."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=PAYSIM_DATA_PATH,
        help="Source PaySim CSV path.",
    )
    parser.add_argument(
        "--train-fraction",
        type=float,
        default=PAYSIM_DEFAULT_TRAIN_FRACTION,
        help="Fraction of unique step values used for training (default: 0.80).",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=PAYSIM_DEFAULT_SAMPLE_SIZE,
        help="Rows to write to paysim_sample.csv from the test split (0 to skip).",
    )
    parser.add_argument(
        "--train-output",
        type=Path,
        default=PAYSIM_TRAIN_DATA_PATH,
        help="Output path for the training CSV.",
    )
    parser.add_argument(
        "--test-output",
        type=Path,
        default=PAYSIM_TEST_DATA_PATH,
        help="Output path for the test/replay CSV.",
    )
    parser.add_argument(
        "--sample-output",
        type=Path,
        default=PAYSIM_SAMPLE_DATA_PATH,
        help="Output path for the optional dev sample CSV.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if not args.input.exists():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 1

    print(f"Loading {args.input}...")
    dataframe = load_paysim(args.input)
    print(summarize_split("full", dataframe))

    train_df, test_df, last_train_step = split_by_step(
        dataframe,
        train_fraction=args.train_fraction,
    )

    args.train_output.parent.mkdir(parents=True, exist_ok=True)
    train_df.to_csv(args.train_output, index=False)
    test_df.to_csv(args.test_output, index=False)

    print()
    print(f"Train/test boundary: last training step = {last_train_step}")
    print(summarize_split("train", train_df))
    print(summarize_split("test", test_df))
    print()
    print(f"Wrote {args.train_output}")
    print(f"Wrote {args.test_output}")

    if args.sample_size > 0:
        sample_df = test_df.head(args.sample_size).copy()
        sample_df.to_csv(args.sample_output, index=False)
        print(f"Wrote {args.sample_output} ({len(sample_df):,} rows)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
