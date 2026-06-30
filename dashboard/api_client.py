
"""HTTP client for the FraudShield FastAPI backend."""

from __future__ import annotations

import os
from typing import Any

import httpx

FASTAPI_URL = os.getenv("FASTAPI_URL", "http://localhost:8000")


class ApiClient:
    def __init__(self, base_url: str = FASTAPI_URL, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        response = httpx.get(
            f"{self.base_url}{path}",
            params=params,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        response = httpx.post(
            f"{self.base_url}{path}",
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def health(self) -> dict[str, Any]:
        return self._get("/health")

    def metrics(self, source: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if source:
            params["source"] = source
        return self._get("/api/dashboard/metrics", params or None)

    def recent_alerts(self, limit: int = 20) -> list[dict[str, Any]]:
        return self._get("/api/dashboard/recent-alerts", {"limit": limit})

    def fraud_trend(self, days: int = 7) -> list[dict[str, Any]]:
        return self._get("/api/dashboard/fraud-trend", {"days": days})

    def top_risky_customers(self, limit: int = 10) -> list[dict[str, Any]]:
        return self._get("/api/dashboard/top-risky-customers", {"limit": limit})

    def list_alerts(self, status: str | None = None, source: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if status:
            params["status"] = status
        if source:
            params["source"] = source
        return self._get("/api/alerts", params)

    def get_alert(self, alert_id: int) -> dict[str, Any]:
        return self._get(f"/api/alerts/{alert_id}")

    def review_alert(
        self,
        alert_id: int,
        reviewer_name: str,
        review_status: str,
        review_notes: str | None = None,
    ) -> dict[str, Any]:
        return self._post(
            f"/api/alerts/{alert_id}/review",
            {
                "reviewer_name": reviewer_name,
                "review_status": review_status,
                "review_notes": review_notes,
            },
        )

    def resolve_alert(
        self,
        alert_id: int,
        reviewer_name: str,
        status: str,
        review_notes: str | None = None,
    ) -> dict[str, Any]:
        return self._post(
            f"/api/alerts/{alert_id}/resolve",
            {
                "reviewer_name": reviewer_name,
                "status": status,
                "review_notes": review_notes,
            },
        )

    def list_transactions(
        self,
        customer_id: str | None = None,
        fraud_prediction: bool | None = None,
        category: str | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": limit}
        if customer_id:
            params["customer_id"] = customer_id
        if fraud_prediction is not None:
            params["fraud_prediction"] = fraud_prediction
        if category:
            params["category"] = category
        if source:
            params["source"] = source
        return self._get("/api/transactions", params)

    def customer_risk_profile(self, customer_id: str) -> dict[str, Any]:
        return self._get(f"/api/customers/{customer_id}/risk-profile")

    def customer_transactions(self, customer_id: str, limit: int = 50) -> list[dict[str, Any]]:
        return self._get(
            f"/api/customers/{customer_id}/transactions",
            {"limit": limit},
        )

    def customer_alerts(self, customer_id: str, limit: int = 50) -> list[dict[str, Any]]:
        return self._get(
            f"/api/customers/{customer_id}/alerts",
            {"limit": limit},
        )
