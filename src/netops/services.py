"""Application services coordinating domain, transport, and persistence layers."""

from netops.models import CollectionResult, Inventory
from netops.store import SnapshotStore
from netops.transports.base import TransportError, TransportFactory


def collect_configurations(
    inventory: Inventory,
    factory: TransportFactory,
    store: SnapshotStore,
) -> list[CollectionResult]:
    results = []
    for device in inventory.devices:
        try:
            config = factory.create(device).get_running_config()
            snapshot = store.save(device.hostname, config)
            results.append(CollectionResult(device.hostname, True, snapshot.id, snapshot.config_sha256))
        except (TransportError, OSError, ValueError) as exc:
            results.append(CollectionResult(device.hostname, False, error=str(exc)))
    return results
