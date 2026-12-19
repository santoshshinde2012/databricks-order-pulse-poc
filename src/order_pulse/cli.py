"""Thin CLI entrypoint wiring concrete SOLID implementations."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from order_pulse.generators import (
    DeterministicCourierGenerator,
    DeterministicOrderGenerator,
)
from order_pulse.orchestrator import OrderPulsePipeline
from order_pulse.rules import QualityValidator, default_order_rules
from order_pulse.sinks import default_sink_registry


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="order-pulse",
        description="Generate synthetic Retail Order Pulse landing files for Databricks.",
    )
    parser.add_argument("--count", type=int, default=25, help="Number of base orders")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument(
        "--sink",
        choices=("local", "volume"),
        default="local",
        help="Destination sink type",
    )
    parser.add_argument(
        "--output",
        default="./output/landing",
        help="Local directory or /Volumes/<catalog>/<schema>/<volume> path",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    registry = default_sink_registry()
    sink = registry.create(args.sink, args.output)

    pipeline = OrderPulsePipeline(
        order_generator=DeterministicOrderGenerator(seed=args.seed),
        courier_generator=DeterministicCourierGenerator(seed=args.seed),
        validator=QualityValidator(default_order_rules()),
        valid_sink=sink,
        quarantine_sink=sink,
    )
    batch = pipeline.run(args.count)
    print(
        f"Generated valid_orders={batch.valid_orders_written} "
        f"quarantined_orders={batch.quarantined_orders_written} "
        f"courier_updates={batch.courier_updates_written}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
