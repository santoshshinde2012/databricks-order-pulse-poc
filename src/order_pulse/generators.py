"""Deterministic synthetic generators for Retail Order Pulse."""

from __future__ import annotations

import random
from collections.abc import Sequence

from order_pulse.models import CourierUpdate, OrderEvent
from order_pulse.protocols import Clock

REGIONS = ("north", "south", "east", "west")
CARRIERS = ("swiftpost", "metroship", "quickroute")


class FixedClock:
    """Deterministic clock for reproducible generation and testing."""

    def __init__(self, base_epoch: int = 1_700_000_000) -> None:
        self._base_epoch = base_epoch

    def now_epoch(self) -> int:
        return self._base_epoch


class DeterministicOrderGenerator:
    """Produces valid orders, out-of-order CDC updates, and malformed rows."""

    def __init__(
        self,
        seed: int = 42,
        clock: Clock | None = None,
        include_out_of_order: bool = True,
        include_bad_rows: bool = True,
    ) -> None:
        self._seed = seed
        self._clock = clock or FixedClock()
        self._include_out_of_order = include_out_of_order
        self._include_bad_rows = include_bad_rows

    def generate_orders(self, count: int) -> list[OrderEvent]:
        if count < 0:
            raise ValueError("count must be non-negative")

        rng = random.Random(self._seed)
        base = self._clock.now_epoch()
        events: list[OrderEvent] = []

        for idx in range(1, count + 1):
            order_id = f"ORD-{idx:05d}"
            customer_id = f"CUST-{(idx % 50) + 1:04d}"
            region = REGIONS[idx % len(REGIONS)]
            gross = round(rng.uniform(25.0, 280.0), 2)
            discount = round(gross * rng.choice((0.0, 0.05, 0.10, 0.15)), 2)
            net = round(gross - discount, 2)
            status = rng.choice(("PLACED", "SHIPPED", "DELIVERED", "REFUNDED"))

            events.append(
                OrderEvent(
                    order_id=order_id,
                    customer_id=customer_id,
                    customer_email=f"buyer{(idx % 50) + 1}@example.invalid",
                    region=region,
                    status=status,
                    gross_amount=gross,
                    discount_amount=discount,
                    net_amount=net,
                    updated_at_epoch=base + idx * 60,
                )
            )

        if self._include_out_of_order and count >= 2:
            # Emit a newer DELIVERED event followed by a late-arriving PLACED event
            # with an earlier updated_at_epoch to test AUTO CDC sequencing.
            target = events[0]
            events.append(
                OrderEvent(
                    order_id=target.order_id,
                    customer_id=target.customer_id,
                    customer_email=target.customer_email,
                    region=target.region,
                    status="DELIVERED",
                    gross_amount=target.gross_amount,
                    discount_amount=target.discount_amount,
                    net_amount=target.net_amount,
                    updated_at_epoch=target.updated_at_epoch + 7200,
                )
            )
            events.append(
                OrderEvent(
                    order_id=target.order_id,
                    customer_id=target.customer_id,
                    customer_email=target.customer_email,
                    region=target.region,
                    status="PLACED",
                    gross_amount=target.gross_amount,
                    discount_amount=target.discount_amount,
                    net_amount=target.net_amount,
                    updated_at_epoch=target.updated_at_epoch - 300,
                )
            )

        if self._include_bad_rows and count >= 1:
            # Intentional negative total + missing customer_id for quarantine expectations.
            events.append(
                OrderEvent(
                    order_id="ORD-BAD-001",
                    customer_id="CUST-0099",
                    customer_email="badrow1@example.invalid",
                    region="north",
                    status="PLACED",
                    gross_amount=-40.0,
                    discount_amount=0.0,
                    net_amount=-40.0,
                    updated_at_epoch=base + 9999,
                )
            )
            events.append(
                OrderEvent(
                    order_id="ORD-BAD-002",
                    customer_id="",
                    customer_email="badrow2@example.invalid",
                    region="south",
                    status="PLACED",
                    gross_amount=50.0,
                    discount_amount=5.0,
                    net_amount=45.0,
                    updated_at_epoch=base + 10050,
                )
            )

        return events


class DeterministicCourierGenerator:
    """Produces courier delivery files, including schema-drift fields for Auto Loader."""

    def __init__(self, seed: int = 42, include_schema_drift: bool = True) -> None:
        self._seed = seed
        self._include_schema_drift = include_schema_drift

    def generate_courier_updates(
        self, orders: Sequence[OrderEvent]
    ) -> list[CourierUpdate]:
        rng = random.Random(self._seed + 101)
        seen_orders: set[str] = set()
        updates: list[CourierUpdate] = []

        for idx, order in enumerate(orders, start=1):
            if order.order_id in seen_orders or order.net_amount < 0 or not order.customer_id:
                continue
            seen_orders.add(order.order_id)
            extra = (
                {"partner_hub_code": f"HUB-{idx % 7}"}
                if self._include_schema_drift and idx % 5 == 0
                else {}
            )
            updates.append(
                CourierUpdate(
                    shipment_id=f"SHP-{idx:05d}",
                    order_id=order.order_id,
                    carrier=CARRIERS[idx % len(CARRIERS)],
                    milestone="DELIVERED" if order.status == "DELIVERED" else "IN_TRANSIT",
                    delivery_hours=round(rng.uniform(12.0, 96.0), 1),
                    event_epoch=order.updated_at_epoch + 3600,
                    extra_metadata=extra,
                )
            )

        return updates
