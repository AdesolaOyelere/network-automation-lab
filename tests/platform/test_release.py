import io
import json
import tarfile
import zipfile

import pytest

from netops.release import build_release_manifest, write_release_files


def create_project_and_artifacts(tmp_path, version="1.2.3"):
    project = tmp_path / "pyproject.toml"
    project.write_text(
        f'[project]\nname = "network-automation-lab"\nversion = "{version}"\n'
        'requires-python = ">=3.11"\ndependencies = ["PyYAML>=6"]\n'
    )
    dist = tmp_path / "dist"
    dist.mkdir()
    wheel = dist / f"network_automation_lab-{version}-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(f"network_automation_lab-{version}.dist-info/METADATA",
                         f"Metadata-Version: 2.4\nVersion: {version}\n")
        archive.writestr(f"network_automation_lab-{version}.dist-info/entry_points.txt",
                         "[console_scripts]\nnetops = netops.cli:main\n")
    source = dist / f"network_automation_lab-{version}.tar.gz"
    with tarfile.open(source, "w:gz") as archive:
        for name, content in {
            f"network_automation_lab-{version}/PKG-INFO": f"Metadata-Version: 2.4\nVersion: {version}\n",
            f"network_automation_lab-{version}/pyproject.toml": project.read_text(),
        }.items():
            data = content.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
    return project, dist


def test_release_manifest_verifies_archives_and_writes_checksums(tmp_path):
    project, dist = create_project_and_artifacts(tmp_path)
    manifest = build_release_manifest(dist, project, tag="v1.2.3")
    assert manifest["version"] == "1.2.3"
    assert [item["type"] for item in manifest["artifacts"]] == ["sdist", "wheel"]
    manifest_path, checksum_path = write_release_files(manifest, dist)
    assert json.loads(manifest_path.read_text()) == manifest
    checksums = checksum_path.read_text()
    assert "release-manifest.json" in checksums
    assert all(item["filename"] in checksums for item in manifest["artifacts"])


def test_release_rejects_wrong_tag_and_missing_console_entry(tmp_path):
    project, dist = create_project_and_artifacts(tmp_path)
    with pytest.raises(ValueError, match="does not match"):
        build_release_manifest(dist, project, tag="v9.9.9")
    wheel = dist / "network_automation_lab-1.2.3-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("broken.dist-info/METADATA", "Version: 1.2.3\n")
        archive.writestr("broken.dist-info/entry_points.txt", "")
    with pytest.raises(ValueError, match="console entry"):
        build_release_manifest(dist, project)
