"""Dependency Inversion tests injecting pure in-memory doubles into OrderPulsePipeline."""

from order_pulse.generators import (
    DeterministicCourierGenerator,
    DeterministicOrderGenerator,
)
from order_pulse.orchestrator import OrderPulsePipeline
from order_pulse.rules import QualityValidator, default_order_rules
from order_pulse.sinks import InMemorySink


def test_pipeline_routes_valid_and_quarantined_records_cleanly() -> None:
    valid_sink = InMemorySink()
    quarantine_sink = InMemorySink()

    pipeline = OrderPulsePipeline(
        order_generator=DeterministicOrderGenerator(
            seed=42, include_out_of_order=True, include_bad_rows=True
        ),
        courier_generator=DeterministicCourierGenerator(seed=42),
        validator=QualityValidator(default_order_rules()),
        valid_sink=valid_sink,
        quarantine_sink=quarantine_sink,
    )

    batch = pipeline.run(order_count=8)

    assert batch.valid_orders_written == 10
    assert batch.quarantined_orders_written == 2
    assert batch.courier_updates_written == 8

    assert len(valid_sink.streams["orders_raw"]) == 10
    assert len(quarantine_sink.streams["orders_quarantine"]) == 2
    assert len(valid_sink.streams["courier_updates"]) == 8
