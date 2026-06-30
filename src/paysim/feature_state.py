
"""Stateful streaming feature helpers for PaySim events."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pandas as pd


def parse_event_time(event_time: str) -> datetime:
    timestamp = pd.to_datetime(event_time, utc=True, errors="raise")
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.to_pydatetime()


@dataclass
class PaySimStreamingFeatures:
    time_diff_seconds: float
    transaction_count_5m: int
    transaction_count_1h: int
    total_amount_5m: float
    total_amount_1h: float
    rolling_avg_amount: float
    amount_deviation: float
    origin_balance_change: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "time_diff_seconds": self.time_diff_seconds,
            "transaction_count_5m": self.transaction_count_5m,
            "transaction_count_1h": self.transaction_count_1h,
            "total_amount_5m": round(self.total_amount_5m, 2),
            "total_amount_1h": round(self.total_amount_1h, 2),
            "rolling_avg_amount": round(self.rolling_avg_amount, 2),
            "amount_deviation": round(self.amount_deviation, 2),
            "origin_balance_change": round(self.origin_balance_change, 2),
        }


def compute_streaming_features(
    event: dict[str, Any],
    history_events: list[dict[str, Any]],
) -> PaySimStreamingFeatures:
    """Calculate rolling behavioral features from prior PaySim events for the same account."""
    current_time = parse_event_time(event["event_time"])
    current_amount = float(event["amount"])

    history_points: list[tuple[datetime, float]] = []
    for prior in history_events:
        history_points.append(
            (parse_event_time(prior["event_time"]), float(prior["amount"]))
        )

    if history_points:
        last_time = max(point[0] for point in history_points)
        time_diff_seconds = max((current_time - last_time).total_seconds(), 0.0)
    else:
        time_diff_seconds = 0.0

    five_minutes_ago = current_time.timestamp() - 300
    one_hour_ago = current_time.timestamp() - 3600

    recent_5m = [
        amount
        for event_time, amount in history_points
        if event_time.timestamp() >= five_minutes_ago
    ]
    recent_1h = [
        amount
        for event_time, amount in history_points
        if event_time.timestamp() >= one_hour_ago
    ]

    prior_amounts = [amount for _, amount in history_points]
    rolling_avg_amount = (
        sum(prior_amounts) / len(prior_amounts) if prior_amounts else current_amount
    )

    origin_balance_change = float(event["oldbalance_orig"]) - float(event["newbalance_orig"])

    return PaySimStreamingFeatures(
        time_diff_seconds=time_diff_seconds,
        transaction_count_5m=len(recent_5m),
        transaction_count_1h=len(recent_1h),
        total_amount_5m=sum(recent_5m),
        total_amount_1h=sum(recent_1h),
        rolling_avg_amount=rolling_avg_amount,
        amount_deviation=current_amount - rolling_avg_amount,
        origin_balance_change=origin_balance_change,
    )
