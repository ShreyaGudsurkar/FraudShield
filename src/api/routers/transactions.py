
from fastapi import APIRouter, Query

from ..models import TransactionSummary
from ..services import TransactionService

router = APIRouter(prefix="/api/transactions", tags=["transactions"])
transaction_service = TransactionService()


@router.get("", response_model=list[TransactionSummary])
def list_transactions(
    customer_id: str | None = None,
    fraud_prediction: bool | None = None,
    category: str | None = None,
    source: str | None = None,
    limit: int = Query(default=100, le=500),
) -> list[TransactionSummary]:
    return transaction_service.list_transactions(
        customer_id=customer_id,
        fraud_prediction=fraud_prediction,
        category=category,
        source=source,
        limit=limit,
    )


@router.get("/{transaction_id}", response_model=TransactionSummary)
def get_transaction(transaction_id: str) -> TransactionSummary:
    return transaction_service.get_transaction(transaction_id)
