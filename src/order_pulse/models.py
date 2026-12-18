"""Immutable domain models for Retail Order Pulse (Single Responsibility)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class OrderEvent:
    """Single checkout or order-status CDC event."""

    order_id: str
    customer_id: str
    customer_email: str
    region: str
    status: str
    gross_amount: float
    discount_amount: float
    net_amount: float
    updated_at_epoch: int
    operation: str = "UPSERT"

    def to_record(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CourierUpdate:
    """Courier delivery milestone landed as cloud JSON."""

    shipment_id: str
    order_id: str
    carrier: str
    milestone: str
    delivery_hours: float
    event_epoch: int
    extra_metadata: dict[str, Any] = field(default_factory=dict)

    def to_record(self) -> dict[str, Any]:
        payload = asdict(self)
        extra = payload.pop("extra_metadata")
        payload.update(extra)
        return payload


@dataclass(frozen=True)
class QualityViolation:
    """Explains why a record failed a quality expectation."""

    rule_name: str
    reason: str


@dataclass(frozen=True)
class ValidationResult:
    """Separates valid records from quarantined records with reasons."""

    valid_records: tuple[dict[str, Any], ...]
    quarantined_records: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class PulseBatch:
    """Summary returned by an end-to-end generation and routing run."""

    valid_orders_written: int
    quarantined_orders_written: int
    courier_updates_written: int
