"""Transport boundary for configuration collection."""

from typing import Protocol

from netops.models import Device


class TransportError(RuntimeError):
    """Raised when a device transport operation fails."""


class ConfigTransport(Protocol):
    device: Device

    def get_running_config(self) -> str:
        """Return the current device configuration as text."""


class TransportFactory(Protocol):
    def create(self, device: Device) -> ConfigTransport:
        """Create a transport bound to one inventory device."""
