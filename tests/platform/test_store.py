import hashlib

import pytest

from netops.store import SnapshotStore


def test_save_list_filter_and_get_snapshot(tmp_path):
    store = SnapshotStore(tmp_path / "netops.db")
    first = store.save("r1", "hostname r1\n", captured_at="2026-01-01T00:00:00+00:00")
    second = store.save("r2", "hostname r2\n", captured_at="2026-01-02T00:00:00+00:00")
    assert first.config_sha256 == hashlib.sha256(b"hostname r1\n").hexdigest()
    assert [item.id for item in store.list()] == [second.id, first.id]
    assert store.list(hostname="r1") == [first]
    assert store.get(first.id) == first
    assert store.get(999) is None


def test_empty_configuration_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        SnapshotStore(tmp_path / "netops.db").save("r1", "  \n")
