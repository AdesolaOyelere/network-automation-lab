import pytest

from netops.credentials import Credential, CredentialError, EnvironmentCredentialProvider, check_inventory_credentials
from netops.models import Inventory, ValidationError


def inventory(reference="branch-admin"):
    return Inventory.from_dict({"devices": [{"hostname": "r1", "address": "192.0.2.1",
                                              "vendor": "ios", "platform": "iosxe",
                                              "credential_ref": reference}]})


def test_environment_provider_resolves_complete_reference_and_redacts_repr():
    provider = EnvironmentCredentialProvider({
        "NETOPS_CREDENTIAL_BRANCH_ADMIN_USERNAME": "automation",
        "NETOPS_CREDENTIAL_BRANCH_ADMIN_PASSWORD": "super-secret",
    })
    credential = provider.get("branch-admin")
    assert credential == Credential("automation", "super-secret")
    assert "super-secret" not in repr(credential)
    assert "<redacted>" in repr(credential)


def test_provider_rejects_missing_incomplete_and_invalid_references():
    provider = EnvironmentCredentialProvider({"NETOPS_CREDENTIAL_X_USERNAME": "automation"})
    assert not provider.available("x")
    with pytest.raises(CredentialError, match="unavailable"):
        provider.get("x")
    with pytest.raises(ValidationError, match="invalid credential"):
        provider.get("../../x")


def test_readiness_never_returns_secret_values():
    secret = "must-not-leak"
    provider = EnvironmentCredentialProvider({
        "NETOPS_CREDENTIAL_BRANCH_ADMIN_USERNAME": "automation",
        "NETOPS_CREDENTIAL_BRANCH_ADMIN_PASSWORD": secret,
    })
    result = check_inventory_credentials(inventory(), provider)
    assert result["ready"] and result["summary"] == {"devices": 1, "required": 1, "missing": 0}
    assert secret not in repr(result)
