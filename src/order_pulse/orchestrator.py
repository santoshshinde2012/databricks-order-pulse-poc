"""Coordinates generation, validation, and persistence via injected protocols (DIP)."""

from __future__ import annotations

from order_pulse.models import PulseBatch
from order_pulse.protocols import (
    CourierUpdateGenerator,
    OrderEventGenerator,
    RecordSink,
)
from order_pulse.rules import QualityValidator


class OrderPulsePipeline:
    """High-level orchestrator depending strictly on abstractions."""

    def __init__(
        self,
        order_generator: OrderEventGenerator,
        courier_generator: CourierUpdateGenerator,
        validator: QualityValidator,
        valid_sink: RecordSink,
        quarantine_sink: RecordSink,
    ) -> None:
        self._order_generator = order_generator
        self._courier_generator = courier_generator
        self._validator = validator
        self._valid_sink = valid_sink
        self._quarantine_sink = quarantine_sink

    def run(self, order_count: int) -> PulseBatch:
        orders = self._order_generator.generate_orders(order_count)
        order_records = [order.to_record() for order in orders]

        validation = self._validator.validate(order_records)
        valid_written = self._valid_sink.write("orders_raw", validation.valid_records)
        quarantined_written = self._quarantine_sink.write(
            "orders_quarantine", validation.quarantined_records
        )
        # One landing file holding every generated order row, including the
        # intentional bad rows, so Auto Loader can show quarantine in action.
        self._valid_sink.write("orders_raw_batch", order_records)

        courier_updates = self._courier_generator.generate_courier_updates(orders)
        courier_records = [u.to_record() for u in courier_updates]
        courier_written = self._valid_sink.write("courier_updates", courier_records)

        return PulseBatch(
            valid_orders_written=valid_written,
            quarantined_orders_written=quarantined_written,
            courier_updates_written=courier_written,
        )
