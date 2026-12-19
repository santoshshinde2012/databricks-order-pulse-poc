"""Minimal read-only lookup helper illustrating Databricks App / MCP tool boundaries."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol


class OrderRepository(Protocol):
    """Abstract read-only repository over Lakebase or Gold SQL."""

    def fetch_order(self, order_id: str) -> Mapping[str, Any] | None: ...


class OrderStatusService:
    """Single-responsibility lookup service with injected repository (DIP)."""

    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    def lookup(self, order_id: str) -> dict[str, Any]:
        record = self._repository.fetch_order(order_id)
        if record is None:
            return {"found": False, "order_id": order_id}
        return {
            "found": True,
            "order_id": record["order_id"],
            "status": record["status"],
            "carrier": record.get("carrier"),
            "delivery_hours": record.get("delivery_hours"),
        }
