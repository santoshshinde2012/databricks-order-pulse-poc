"""Narrow behavioral contracts (Interface Segregation & Dependency Inversion)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, runtime_checkable

from order_pulse.models import (
    CourierUpdate,
    OrderEvent,
    QualityViolation,
    ValidationResult,
)


@runtime_checkable
class Clock(Protocol):
    """Provides deterministic or wall-clock epoch seconds."""

    def now_epoch(self) -> int: ...


@runtime_checkable
class OrderEventGenerator(Protocol):
    """Generates checkout and CDC order events."""

    def generate_orders(self, count: int) -> Sequence[OrderEvent]: ...


@runtime_checkable
class CourierUpdateGenerator(Protocol):
    """Generates courier shipment milestone files."""

    def generate_courier_updates(
        self, orders: Sequence[OrderEvent]
    ) -> Sequence[CourierUpdate]: ...


@runtime_checkable
class QualityRule(Protocol):
    """Evaluates a single data quality invariant on a record."""

    @property
    def name(self) -> str: ...

    def check(self, record: Mapping[str, Any]) -> QualityViolation | None: ...


@runtime_checkable
class RecordSink(Protocol):
    """Persists a batch of JSON-serializable records for a named stream."""

    def write(self, stream_name: str, records: Sequence[Mapping[str, Any]]) -> int: ...


@runtime_checkable
class RecordValidator(Protocol):
    """Splits records into valid and quarantined groups."""

    def validate(self, records: Sequence[Mapping[str, Any]]) -> ValidationResult: ...
