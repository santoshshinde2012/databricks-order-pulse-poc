"""Extensible data quality rules and validator (Open/Closed Principle)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from order_pulse.models import QualityViolation, ValidationResult
from order_pulse.protocols import QualityRule

ALLOWED_STATUSES = frozenset({"PLACED", "SHIPPED", "DELIVERED", "REFUNDED", "CANCELLED"})


class PositiveTotalRule:
    """Rejects orders with negative gross or net totals."""

    @property
    def name(self) -> str:
        return "positive_order_total"

    def check(self, record: Mapping[str, Any]) -> QualityViolation | None:
        net = record.get("net_amount")
        gross = record.get("gross_amount")
        if net is None or gross is None or net < 0 or gross < 0:
            return QualityViolation(
                rule_name=self.name,
                reason="gross_amount and net_amount must be non-negative",
            )
        return None


class RequiredCustomerIdRule:
    """Rejects orders missing a non-empty customer_id."""

    @property
    def name(self) -> str:
        return "required_customer_id"

    def check(self, record: Mapping[str, Any]) -> QualityViolation | None:
        customer_id = record.get("customer_id")
        if not isinstance(customer_id, str) or not customer_id.strip():
            return QualityViolation(
                rule_name=self.name,
                reason="customer_id must be a non-empty string",
            )
        return None


class ValidOrderStatusRule:
    """Rejects orders with an unknown status."""

    @property
    def name(self) -> str:
        return "valid_order_status"

    def check(self, record: Mapping[str, Any]) -> QualityViolation | None:
        status = record.get("status")
        if status not in ALLOWED_STATUSES:
            return QualityViolation(
                rule_name=self.name,
                reason=f"status {status!r} is not in allowed set",
            )
        return None


class QualityValidator:
    """Applies any sequence of QualityRule strategies without modifying core logic."""

    def __init__(self, rules: Sequence[QualityRule]) -> None:
        self._rules = tuple(rules)

    def validate(self, records: Sequence[Mapping[str, Any]]) -> ValidationResult:
        valid: list[dict[str, Any]] = []
        quarantined: list[dict[str, Any]] = []

        for record in records:
            violations = [
                v for rule in self._rules if (v := rule.check(record)) is not None
            ]
            if violations:
                quarantined.append(
                    {
                        **dict(record),
                        "quarantine_reasons": [
                            f"{v.rule_name}: {v.reason}" for v in violations
                        ],
                    }
                )
            else:
                valid.append(dict(record))

        return ValidationResult(
            valid_records=tuple(valid),
            quarantined_records=tuple(quarantined),
        )


def default_order_rules() -> tuple[QualityRule, ...]:
    """Returns the standard set of order quality rules."""
    return (
        PositiveTotalRule(),
        RequiredCustomerIdRule(),
        ValidOrderStatusRule(),
    )
