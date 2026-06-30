
from fastapi import APIRouter, Query

from ..models import AlertDetail, AlertSummary, ResolveRequest, ReviewRequest, TransactionSummary
from ..services import AlertService, TransactionService

router = APIRouter(prefix="/api/alerts", tags=["alerts"])
alert_service = AlertService()


@router.get("", response_model=list[AlertSummary])
def list_alerts(
    status: str | None = None,
    source: str | None = None,
    limit: int = Query(default=100, le=500),
) -> list[AlertSummary]:
    return alert_service.list_alerts(status=status, source=source, limit=limit)


@router.get("/{alert_id}", response_model=AlertDetail)
def get_alert(alert_id: int) -> AlertDetail:
    return alert_service.get_alert(alert_id)


@router.post("/{alert_id}/review", response_model=AlertDetail)
def review_alert(alert_id: int, payload: ReviewRequest) -> AlertDetail:
    return alert_service.review_alert(alert_id, payload)


@router.post("/{alert_id}/resolve", response_model=AlertDetail)
def resolve_alert(alert_id: int, payload: ResolveRequest) -> AlertDetail:
    return alert_service.resolve_alert(alert_id, payload)
