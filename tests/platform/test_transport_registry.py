import pytest

from netops.models import ValidationError
from netops.transports import (
    TransportAdapter,
    TransportCapability,
    TransportRegistry,
    default_transport_registry,
)


def test_default_registry_exposes_only_offline_mock_with_explicit_capabilities():
    assert default_transport_registry().describe() == [{
        "name": "mock",
        "capabilities": ["collect-config", "replace-config"],
        "offline": True,
    }]


def test_registry_rejects_duplicate_unknown_and_unsupported_adapters():
    registry = TransportRegistry()
    adapter = TransportAdapter("read-only", frozenset({TransportCapability.COLLECT_CONFIG}), lambda options: None)
    registry.register(adapter)
    with pytest.raises(ValidationError, match="already registered"):
        registry.register(adapter)
    with pytest.raises(ValidationError, match="unknown transport"):
        registry.create("missing", TransportCapability.COLLECT_CONFIG)
    with pytest.raises(ValidationError, match="does not support replace-config"):
        registry.create("read-only", TransportCapability.REPLACE_CONFIG)
