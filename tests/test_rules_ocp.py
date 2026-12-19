"""Tests Open/Closed extensibility and quarantine routing for QualityValidator."""

from collections.abc import Mapping
from typing import Any

from order_pulse.models import QualityViolation
from order_pulse.rules import QualityValidator, default_order_rules


class MaxDiscountRule:
    """Custom rule added without editing QualityValidator (Open/Closed Principle)."""

    @property
    def name(self) -> str:
        return "max_discount_cap"

    def check(self, record: Mapping[str, Any]) -> QualityViolation | None:
        if float(record.get("discount_amount", 0.0)) > 100.0:
            return QualityViolation(self.name, "discount_amount exceeds 100.0")
        return None


def test_default_rules_quarantine_bad_rows() -> None:
    validator = QualityValidator(default_order_rules())
    records = [
        {"order_id": "ORD-1", "customer_id": "CUST-1", "status": "PLACED", "gross_amount": 50.0, "net_amount": 50.0},
        {"order_id": "ORD-2", "customer_id": "CUST-2", "status": "PLACED", "gross_amount": -10.0, "net_amount": -10.0},
        {"order_id": "ORD-3", "customer_id": "", "status": "UNKNOWN", "gross_amount": 20.0, "net_amount": 20.0},
    ]
    result = validator.validate(records)
    assert len(result.valid_records) == 1
    assert len(result.quarantined_records) == 2
    assert any("positive_order_total" in r for r in result.quarantined_records[0]["quarantine_reasons"])
    assert len(result.quarantined_records[1]["quarantine_reasons"]) == 2


def test_custom_rule_extends_validator_without_modifying_core() -> None:
    validator = QualityValidator((*default_order_rules(), MaxDiscountRule()))
    records = [
        {
            "order_id": "ORD-9",
            "customer_id": "CUST-9",
            "status": "PLACED",
            "gross_amount": 200.0,
            "discount_amount": 150.0,
            "net_amount": 50.0,
        }
    ]
    result = validator.validate(records)
    assert len(result.valid_records) == 0
    assert len(result.quarantined_records) == 1
    assert result.quarantined_records[0]["quarantine_reasons"] == [
        "max_discount_cap: discount_amount exceeds 100.0"
    ]
