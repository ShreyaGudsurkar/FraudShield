
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AlertSummary(BaseModel):
    alert_id: int
    transaction_id: str
    customer_id: str
    fraud_probability: float
    risk_level: str | None = None
    reason_codes: list[str] = Field(default_factory=list)
    status: str
    amount: float | None = None
    category: str | None = None
    source: str | None = None
    event_time: datetime | None = None
    created_at: datetime


class AlertDetail(AlertSummary):
    model_version: str | None = None
    streaming_features: dict[str, Any] | None = None
    reviews: list["ReviewRecord"] = Field(default_factory=list)


class ReviewRecord(BaseModel):
    review_id: int
    alert_id: int
    reviewer_name: str
    review_status: str
    review_notes: str | None = None
    reviewed_at: datetime


class ReviewRequest(BaseModel):
    reviewer_name: str
    review_status: str = "UNDER_REVIEW"
    review_notes: str | None = None


class ResolveRequest(BaseModel):
    reviewer_name: str
    status: str
    review_notes: str | None = None


class TransactionSummary(BaseModel):
    transaction_id: str
    customer_id: str
    event_time: datetime
    amount: float
    category: str | None = None
    source: str
    fraud_probability: float
    fraud_prediction: bool
    risk_level: str | None = None
    model_version: str | None = None
    reason_codes: list[str] = Field(default_factory=list)


class CustomerRiskProfile(BaseModel):
    customer_id: str
    latest_fraud_probability: float | None = None
    latest_risk_level: str | None = None
    latest_event_time: str | None = None
    latest_transaction_id: str | None = None
    transaction_velocity_5m: int | None = None
    recent_transactions: list[dict[str, Any]] = Field(default_factory=list)


class DashboardMetrics(BaseModel):
    total_transactions: int
    flagged_transactions: int
    open_alerts: int
    fraud_rate: float


class FraudTrendPoint(BaseModel):
    bucket_date: str
    alert_count: int


class RiskyCustomer(BaseModel):
    customer_id: str
    alert_count: int
    max_fraud_probability: float
