
from typing import Any

from fastapi import APIRouter, Query

from ..models import DashboardMetrics, FraudTrendPoint, RiskyCustomer
from ..services import DashboardService

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
dashboard_service = DashboardService()


@router.get("/metrics", response_model=DashboardMetrics)
def get_metrics(source: str | None = None) -> DashboardMetrics:
    return dashboard_service.get_metrics(source=source)


@router.get("/recent-alerts")
def get_recent_alerts(limit: int = Query(default=20, le=100)) -> list[dict[str, Any]]:
    return dashboard_service.get_recent_alerts(limit=limit)


@router.get("/fraud-trend", response_model=list[FraudTrendPoint])
def get_fraud_trend(days: int = Query(default=7, ge=1, le=90)) -> list[FraudTrendPoint]:
    return dashboard_service.get_fraud_trend(days=days)


@router.get("/top-risky-customers", response_model=list[RiskyCustomer])
def get_top_risky_customers(limit: int = Query(default=10, le=50)) -> list[RiskyCustomer]:
    return dashboard_service.get_top_risky_customers(limit=limit)
