"""Explicit, capability-aware registry for approved transport adapters."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from netops.models import ValidationError
from netops.transports.base import TransportFactory
from netops.transports.mock import MockTransportFactory


class TransportCapability(StrEnum):
    COLLECT_CONFIG = "collect-config"
    REPLACE_CONFIG = "replace-config"


FactoryBuilder = Callable[[Mapping[str, Any]], TransportFactory]


@dataclass(frozen=True)
class TransportAdapter:
    name: str
    capabilities: frozenset[TransportCapability]
    build: FactoryBuilder
    offline: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "capabilities": sorted(capability.value for capability in self.capabilities),
            "offline": self.offline,
        }


class TransportRegistry:
    """Allowlisted adapter registry; it never imports untrusted entry points."""

    def __init__(self) -> None:
        self._adapters: dict[str, TransportAdapter] = {}

    def register(self, adapter: TransportAdapter) -> None:
        name = adapter.name.strip().lower()
        if not name or name != adapter.name:
            raise ValidationError("transport adapter name must be normalized and non-empty")
        if name in self._adapters:
            raise ValidationError(f"transport adapter {name!r} is already registered")
        self._adapters[name] = adapter

    def describe(self) -> list[dict[str, object]]:
        return [self._adapters[name].to_dict() for name in sorted(self._adapters)]

    def create(self, name: str, capability: TransportCapability, **options: Any) -> TransportFactory:
        adapter = self._adapters.get(name.strip().lower())
        if adapter is None:
            choices = ", ".join(sorted(self._adapters)) or "none"
            raise ValidationError(f"unknown transport {name!r}; available: {choices}")
        if capability not in adapter.capabilities:
            raise ValidationError(f"transport {adapter.name!r} does not support {capability.value}")
        return adapter.build(options)


def default_transport_registry() -> TransportRegistry:
    registry = TransportRegistry()
    registry.register(TransportAdapter(
        name="mock",
        capabilities=frozenset({TransportCapability.COLLECT_CONFIG, TransportCapability.REPLACE_CONFIG}),
        build=_build_mock,
        offline=True,
    ))
    return registry


def _build_mock(options: Mapping[str, Any]) -> TransportFactory:
    fixture = options.get("fixture")
    if fixture is None:
        raise ValidationError("mock transport requires --fixture")
    return MockTransportFactory(fixture)
