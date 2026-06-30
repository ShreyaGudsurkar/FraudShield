
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import alerts, customers, metrics, transactions

app = FastAPI(
    title="FraudShield API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(alerts.router)
app.include_router(transactions.router)
app.include_router(customers.router)
app.include_router(metrics.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
