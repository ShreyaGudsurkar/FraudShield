
from fastapi import APIRouter, Query

from ..models import AlertSummary, CustomerRiskProfile, TransactionSummary
from ..services import CustomerService

router = APIRouter(prefix="/api/customers", tags=["customers"])
customer_service = CustomerService()


@router.get("/{customer_id}/risk-profile", response_model=CustomerRiskProfile)
def get_risk_profile(customer_id: str) -> CustomerRiskProfile:
    return customer_service.get_risk_profile(customer_id)


@router.get("/{customer_id}/transactions", response_model=list[TransactionSummary])
def get_customer_transactions(
    customer_id: str,
    limit: int = Query(default=50, le=500),
) -> list[TransactionSummary]:
    return customer_service.get_customer_transactions(customer_id, limit=limit)


@router.get("/{customer_id}/alerts", response_model=list[AlertSummary])
def get_customer_alerts(
    customer_id: str,
    limit: int = Query(default=50, le=500),
) -> list[AlertSummary]:
    return customer_service.get_customer_alerts(customer_id, limit=limit)
