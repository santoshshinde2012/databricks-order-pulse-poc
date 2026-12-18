"""Tests for the landing batch file and validator substitution in OrderPulsePipeline."""

import json
from pathlib import Path

from order_pulse.cli import main
from order_pulse.generators import (
    DeterministicCourierGenerator,
    DeterministicOrderGenerator,
)
from order_pulse.models import ValidationResult
from order_pulse.orchestrator import OrderPulsePipeline
from order_pulse.protocols import RecordValidator
from order_pulse.rules import QualityValidator, default_order_rules
from order_pulse.sinks import InMemorySink, LocalJsonlSink


def build_pipeline(valid_sink, quarantine_sink, validator=None) -> OrderPulsePipeline:
    return OrderPulsePipeline(
        order_generator=DeterministicOrderGenerator(seed=42),
        courier_generator=DeterministicCourierGenerator(seed=42),
        validator=validator or QualityValidator(default_order_rules()),
        valid_sink=valid_sink,
        quarantine_sink=quarantine_sink,
    )


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_cli_writes_landing_batch_with_good_and_bad_rows(tmp_path: Path) -> None:
    assert main(["--count", "25", "--seed", "42", "--output", str(tmp_path)]) == 0

    batch = read_jsonl(tmp_path / "orders_raw_batch.jsonl")
    good = read_jsonl(tmp_path / "orders_raw.jsonl")
    bad = read_jsonl(tmp_path / "orders_quarantine.jsonl")
    courier = read_jsonl(tmp_path / "courier_updates.jsonl")

    assert len(batch) == 29
    assert len(good) == 27
    assert len(bad) == 2
    assert len(courier) == 25
    assert sorted(r["order_id"] for r in batch if r["order_id"].startswith("ORD-BAD")) == [
        "ORD-BAD-001",
        "ORD-BAD-002",
    ]
    # The batch holds every generated row: the good rows plus the bad rows.
    assert len(batch) == len(good) + len(bad)


def test_batch_rows_keep_the_original_order_columns() -> None:
    sink = InMemorySink()
    build_pipeline(sink, InMemorySink()).run(25)
    batch = sink.streams["orders_raw_batch"]
    assert len(batch) == 29
    assert all("quarantine_reasons" not in row for row in batch)
    assert {"order_id", "customer_id", "customer_email", "region", "status", "net_amount", "updated_at_epoch"} <= set(batch[0])


class AcceptAllValidator:
    """Alternative RecordValidator used to prove the orchestrator accepts any validator."""

    def validate(self, records) -> ValidationResult:
        return ValidationResult(valid_records=tuple(dict(r) for r in records), quarantined_records=())


def test_orchestrator_accepts_any_record_validator() -> None:
    validator = AcceptAllValidator()
    assert isinstance(validator, RecordValidator)
    assert isinstance(QualityValidator(default_order_rules()), RecordValidator)

    valid_sink = InMemorySink()
    quarantine_sink = InMemorySink()
    batch = build_pipeline(valid_sink, quarantine_sink, validator=validator).run(25)

    assert batch.valid_orders_written == 29
    assert batch.quarantined_orders_written == 0
    assert len(valid_sink.streams["orders_raw_batch"]) == 29


def test_local_sink_writes_batch_file(tmp_path: Path) -> None:
    sink = LocalJsonlSink(tmp_path)
    build_pipeline(sink, sink).run(25)
    assert (tmp_path / "orders_raw_batch.jsonl").exists()
