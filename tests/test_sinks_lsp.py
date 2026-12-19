"""Liskov Substitution contract tests for RecordSink implementations."""

from pathlib import Path

import pytest

from order_pulse.protocols import RecordSink
from order_pulse.sinks import (
    DatabricksVolumeSink,
    InMemorySink,
    LocalJsonlSink,
    default_sink_registry,
)


@pytest.mark.parametrize("sink_kind", ["memory", "local"])
def test_record_sinks_are_substitutable(sink_kind: str, tmp_path: Path) -> None:
    sink: RecordSink = InMemorySink() if sink_kind == "memory" else LocalJsonlSink(tmp_path)
    assert isinstance(sink, RecordSink)

    written = sink.write("orders_raw", [{"order_id": "ORD-1"}, {"order_id": "ORD-2"}])
    assert written == 2

    with pytest.raises(ValueError):
        sink.write("nested/bad", [{"order_id": "ORD-3"}])


def test_volume_sink_enforces_unity_catalog_volume_prefix() -> None:
    with pytest.raises(ValueError):
        DatabricksVolumeSink("/tmp/not_a_volume")
    sink = DatabricksVolumeSink("/Volumes/order_pulse/bronze/landing")
    assert isinstance(sink, RecordSink)


def test_sink_registry_extensibility(tmp_path: Path) -> None:
    registry = default_sink_registry()
    sink = registry.create("local", str(tmp_path))
    assert sink.write("courier_updates", [{"shipment_id": "SHP-1"}]) == 1
    assert (tmp_path / "courier_updates.jsonl").exists()
