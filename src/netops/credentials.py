"""Credential-provider boundaries that never serialize secret values."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from netops.models import CREDENTIAL_REF_RE, ValidationError


class CredentialError(RuntimeError):
    """Raised when a referenced credential cannot be resolved safely."""


@dataclass(frozen=True, repr=False)
class Credential:
    username: str
    password: str

    def __post_init__(self) -> None:
        if not self.username or not self.password:
            raise CredentialError("credential username and password must be non-empty")

    def __repr__(self) -> str:
        return f"Credential(username={self.username!r}, password=<redacted>)"


class CredentialProvider(Protocol):
    def get(self, reference: str) -> Credential:
        """Resolve one reference without logging or persisting its secret."""

    def available(self, reference: str) -> bool:
        """Return whether the complete credential is available."""


class EnvironmentCredentialProvider:
    """Resolve credentials from NETOPS_CREDENTIAL_<REF>_{USERNAME,PASSWORD}."""

    def __init__(self, environment: Mapping[str, str] | None = None) -> None:
        self._environment = environment if environment is not None else os.environ

    def get(self, reference: str) -> Credential:
        username_key, password_key = self.variable_names(reference)
        username = self._environment.get(username_key, "")
        password = self._environment.get(password_key, "")
        if not username or not password:
            raise CredentialError(f"credential reference {reference!r} is unavailable or incomplete")
        return Credential(username, password)

    def available(self, reference: str) -> bool:
        try:
            self.get(reference)
        except CredentialError:
            return False
        return True

    @staticmethod
    def variable_names(reference: str) -> tuple[str, str]:
        normalized = reference.strip().lower()
        if not CREDENTIAL_REF_RE.fullmatch(normalized):
            raise ValidationError("invalid credential reference")
        stem = normalized.upper().replace("-", "_")
        prefix = f"NETOPS_CREDENTIAL_{stem}"
        return f"{prefix}_USERNAME", f"{prefix}_PASSWORD"


def check_inventory_credentials(inventory, provider: CredentialProvider) -> dict:
    devices = []
    missing = 0
    required = 0
    for device in inventory.devices:
        if device.credential_ref is None:
            devices.append({"hostname": device.hostname, "credential_ref": None,
                            "required": False, "available": True})
            continue
        required += 1
        available = provider.available(device.credential_ref)
        missing += not available
        devices.append({"hostname": device.hostname, "credential_ref": device.credential_ref,
                        "required": True, "available": available})
    return {"ready": missing == 0, "summary": {"devices": len(devices), "required": required, "missing": missing},
            "devices": devices}
