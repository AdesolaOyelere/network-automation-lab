"""Build and verify deterministic metadata for NetOps release artifacts."""

from __future__ import annotations

import hashlib
import json
import tarfile
import tomllib
import zipfile
from pathlib import Path


def build_release_manifest(
    distribution_directory: str | Path,
    project_file: str | Path,
    *,
    tag: str | None = None,
) -> dict:
    dist = Path(distribution_directory)
    project = tomllib.loads(Path(project_file).read_text(encoding="utf-8"))["project"]
    version = project["version"]
    expected_tag = f"v{version}"
    if tag is not None and tag != expected_tag:
        raise ValueError(f"release tag {tag!r} does not match project version {expected_tag!r}")
    stem = project["name"].replace("-", "_")
    wheel = dist / f"{stem}-{version}-py3-none-any.whl"
    source = dist / f"{stem}-{version}.tar.gz"
    missing = [str(path) for path in (wheel, source) if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"missing release artifacts: {', '.join(missing)}")
    _verify_wheel(wheel, version)
    _verify_source(source, version)
    artifacts = [_artifact(source, "sdist"), _artifact(wheel, "wheel")]
    return {
        "schema": "netops-release-v1",
        "package": project["name"],
        "version": version,
        "tag": expected_tag,
        "requires_python": project["requires-python"],
        "dependencies": sorted(project.get("dependencies", [])),
        "artifacts": artifacts,
    }


def write_release_files(manifest: dict, distribution_directory: str | Path) -> tuple[Path, Path]:
    dist = Path(distribution_directory)
    manifest_path = dist / "release-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    checksum_path = dist / "SHA256SUMS"
    paths = [dist / artifact["filename"] for artifact in manifest["artifacts"]] + [manifest_path]
    checksum_path.write_text(
        "".join(f"{_sha256(path)}  {path.name}\n" for path in sorted(paths, key=lambda item: item.name)),
        encoding="utf-8",
    )
    return manifest_path, checksum_path


def _artifact(path: Path, artifact_type: str) -> dict:
    return {"filename": path.name, "type": artifact_type, "bytes": path.stat().st_size, "sha256": _sha256(path)}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_wheel(path: Path, version: str) -> None:
    with zipfile.ZipFile(path) as archive:
        metadata_names = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
        entry_names = [name for name in archive.namelist() if name.endswith(".dist-info/entry_points.txt")]
        if len(metadata_names) != 1 or len(entry_names) != 1:
            raise ValueError("wheel must contain one METADATA and one entry_points.txt")
        metadata = archive.read(metadata_names[0]).decode()
        entries = archive.read(entry_names[0]).decode()
    if f"Version: {version}\n" not in metadata:
        raise ValueError("wheel metadata version does not match project version")
    if "netops = netops.cli:main" not in entries:
        raise ValueError("wheel does not expose the netops console entry point")


def _verify_source(path: Path, version: str) -> None:
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        package_info = [member for member in members if member.name.endswith("/PKG-INFO")]
        project_files = [member for member in members if member.name.endswith("/pyproject.toml")]
        if len(package_info) != 1 or len(project_files) != 1:
            raise ValueError("source distribution must contain PKG-INFO and pyproject.toml")
        extracted = archive.extractfile(package_info[0])
        if extracted is None:
            raise ValueError("cannot read source distribution PKG-INFO")
        metadata = extracted.read().decode()
    if f"Version: {version}\n" not in metadata:
        raise ValueError("source metadata version does not match project version")
