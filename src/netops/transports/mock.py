"""Deterministic offline transport backed by a JSON fixture."""

import json
from pathlib import Path

from netops.models import Device, ValidationError
from netops.transports.base import TransportError


class MockConfigTransport:
    def __init__(self, device: Device, configs: dict[str, str | dict]) -> None:
        self.device = device
        self._configs = configs
        self.commands: list[str] = []

    def get_running_config(self) -> str:
        self.commands.append("show running-config")
        value = self._configs.get(self.device.hostname)
        if value is None:
            raise TransportError(f"no mock configuration for {self.device.hostname}")
        if isinstance(value, dict) and "error" in value:
            raise TransportError(str(value["error"]))
        if isinstance(value, dict):
            value = value.get("config")
        if not isinstance(value, str):
            raise TransportError(f"invalid mock configuration for {self.device.hostname}")
        return value

    def replace_running_config(self, config: str) -> None:
        self.commands.append("configure replace")
        value = self._configs.get(self.device.hostname)
        if isinstance(value, dict):
            if "replace_error" in value:
                raise TransportError(str(value["replace_error"]))
            replacement = value.get("post_replace_config", config)
            self._configs[self.device.hostname] = {**value, "config": replacement}
        else:
            self._configs[self.device.hostname] = config


class MockTransportFactory:
    def __init__(self, fixture_path: str | Path) -> None:
        try:
            data = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValidationError(f"cannot load mock fixture: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("configs"), dict):
            raise ValidationError("mock fixture must contain a configs object")
        self._configs = data["configs"]

    def create(self, device: Device) -> MockConfigTransport:
        return MockConfigTransport(device, self._configs)
