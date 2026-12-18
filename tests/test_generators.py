"""Unit tests for deterministic generation, out-of-order CDC, and schema drift."""

from order_pulse.generators import (
    DeterministicCourierGenerator,
    DeterministicOrderGenerator,
    FixedClock,
)


def test_order_generation_is_deterministic() -> None:
    gen_a = DeterministicOrderGenerator(seed=7, clock=FixedClock(1_700_000_000))
    gen_b = DeterministicOrderGenerator(seed=7, clock=FixedClock(1_700_000_000))
    assert gen_a.generate_orders(10) == gen_b.generate_orders(10)


def test_out_of_order_cdc_sequence_is_emitted() -> None:
    gen = DeterministicOrderGenerator(
        seed=42, include_out_of_order=True, include_bad_rows=False
    )
    events = gen.generate_orders(5)
    ord_1_events = [e for e in events if e.order_id == "ORD-00001"]
    assert len(ord_1_events) == 3
    assert ord_1_events[1].status == "DELIVERED"
    assert ord_1_events[2].status == "PLACED"
    assert ord_1_events[2].updated_at_epoch < ord_1_events[1].updated_at_epoch


def test_courier_generator_includes_schema_drift_field() -> None:
    orders = DeterministicOrderGenerator(seed=42).generate_orders(10)
    updates = DeterministicCourierGenerator(
        seed=42, include_schema_drift=True
    ).generate_courier_updates(orders)
    records = [u.to_record() for u in updates]
    assert len(records) == 10
    assert any("partner_hub_code" in r for r in records)
