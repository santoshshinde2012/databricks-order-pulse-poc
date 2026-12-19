"""Interchangeable RecordSink implementations (Liskov Substitution Principle)."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from order_pulse.protocols import RecordSink


class LocalJsonlSink:
    """Writes newline-delimited JSON files into a local directory."""

    def __init__(self, output_dir: Path) -> None:
        self._output_dir = Path(output_dir)

    def write(self, stream_name: str, records: Sequence[Mapping[str, Any]]) -> int:
        if not stream_name or "/" in stream_name or "\\" in stream_name:
            raise ValueError("stream_name must be a simple non-empty identifier")
        self._output_dir.mkdir(parents=True, exist_ok=True)
        target = self._output_dir / f"{stream_name}.jsonl"
        with target.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(dict(record), sort_keys=True) + "\n")
        return len(records)


class DatabricksVolumeSink:
    """Writes newline-delimited JSON into a Unity Catalog Volume path.

    Drop-in substitute for LocalJsonlSink when running inside Databricks
    or writing to a mounted Volume path (/Volumes/<catalog>/<schema>/<volume>).
    """

    def __init__(self, volume_root: str) -> None:
        if not volume_root.startswith("/Volumes/"):
            raise ValueError("volume_root must start with /Volumes/")
        self._delegate = LocalJsonlSink(Path(volume_root))

    def write(self, stream_name: str, records: Sequence[Mapping[str, Any]]) -> int:
        return self._delegate.write(stream_name, records)


class InMemorySink:
    """Stores written records in memory for fast, isolated unit tests."""

    def __init__(self) -> None:
        self.streams: dict[str, list[dict[str, Any]]] = {}

    def write(self, stream_name: str, records: Sequence[Mapping[str, Any]]) -> int:
        if not stream_name or "/" in stream_name or "\\" in stream_name:
            raise ValueError("stream_name must be a simple non-empty identifier")
        self.streams[stream_name] = [dict(r) for r in records]
        return len(records)


class SinkRegistry:
    """Open/Closed registry mapping sink names to factory callables."""

    def __init__(self) -> None:
        self._factories: dict[str, Callable[[str], RecordSink]] = {}

    def register(self, name: str, factory: Callable[[str], RecordSink]) -> None:
        self._factories[name] = factory

    def create(self, name: str, target: str) -> RecordSink:
        if name not in self._factories:
            raise KeyError(f"Unknown sink type: {name}")
        return self._factories[name](target)


def default_sink_registry() -> SinkRegistry:
    """Registers the built-in local and Unity Catalog Volume sinks."""
    registry = SinkRegistry()
    registry.register("local", lambda path: LocalJsonlSink(Path(path)))
    registry.register("volume", DatabricksVolumeSink)
    return registry
