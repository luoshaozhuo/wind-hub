"""Build one offline-oriented release bundle from a pinned self-owned image.

The bundle contains no third-party images or credentials. The caller supplies
the Ubuntu .deb dependency closure if a completely offline host is targeted.
Image export and the final directory rename are fail-closed operations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_DEPLOY = _ROOT / "deploy"
_CONFIG_PRESETS = _ROOT / "src" / "web_admin" / "release-baseline"
_FILES = (
    "compose.yaml",
    "configuration.yaml",
    "cli.yaml",
    "env.example",
    "windhub_configuration.sqlite3",
    "USAGE.txt",
)
_DIGEST = re.compile(r"^[a-zA-Z0-9_.:/-]+@sha256:[0-9a-f]{64}$")


def _file_digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _copy_regular(source: Path, destination: Path) -> None:
    if source.is_symlink() or not source.is_file():
        raise ValueError(f"required release source is not a regular file: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    destination.chmod(0o644)


def _copy_config_presets(destination: Path, *, include_default_db: bool) -> list[str]:
    names = ["original_db", "default_db"] if include_default_db else ["original_db"]
    baseline_digest = None
    baseline_version = None
    for name in names:
        db = _CONFIG_PRESETS / f"{name}.sqlite3"
        manifest = _CONFIG_PRESETS / f"{name}.manifest.json"
        if any(path.is_symlink() or not path.is_file() for path in (db, manifest)):
            raise ValueError(f"Missing regular release database asset: {name}")
        meta = json.loads(manifest.read_text(encoding="utf-8"))
        expected_hash = meta.get("original_db_sha256") if name == "original_db" else meta.get("sha256")
        expected_size = meta.get("original_db_size") if name == "original_db" else meta.get("size")
        if db.stat().st_size != expected_size or _file_digest(db) != expected_hash:
            raise ValueError(f"Release database checksum mismatch: {name}")
        if name == "original_db":
            baseline_digest = expected_hash
            baseline_version = meta.get("schema_version")
        elif (
            meta.get("kind") != "offline_demo"
            or meta.get("base_sha256") != baseline_digest
            or meta.get("schema_version") != baseline_version
        ):
            raise ValueError("Optional default_db is not based on this release")
        published_name = "working_db" if name == "default_db" else name
        for asset in (db, manifest):
            _copy_regular(asset, destination / asset.name.replace(name, published_name, 1))
    return ["working_db" if name == "default_db" else name for name in names]


def _docker_image_ref(image: str) -> str:
    if _DIGEST.fullmatch(image) is None:
        raise ValueError("release image must be pinned as repository@sha256:<64hex>")
    result = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    resolved = result.stdout.strip()
    if re.fullmatch(r"sha256:[0-9a-f]{64}", resolved) is None:
        raise ValueError("Docker image inspection did not return a canonical digest")
    return resolved


def _prepare_release_seed(source: Path, destination: Path) -> None:
    """Build a verified Schema 2.1 release Seed without mutating the committed source."""
    if source.is_symlink() or not source.is_file():
        raise ValueError("release Seed must be a regular source file")
    source_digest = _file_digest(source)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("refusing to overwrite a release Seed")

    with sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True) as db:
        versions = db.execute("SELECT version FROM meta_db_version").fetchall()
    if versions == [("1.0.0",)]:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.rehearse_configuration_schema",
                "--source",
                str(source),
                "--output",
                str(destination),
            ],
            cwd=_ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
    elif versions == [("2.1.0",)]:
        _copy_regular(source, destination)
    else:
        raise ValueError(f"unsupported release Seed Schema: {versions!r}")
    for command in ("align_standard_seed", "align_dcems_seed"):
        subprocess.run(
            [
                sys.executable,
                "-m",
                f"scripts.deployment.{command}",
                "--source",
                str(destination),
                "--apply",
            ],
            cwd=_ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                f"scripts.deployment.{command}",
                "--source",
                str(destination),
                "--verify",
            ],
            cwd=_ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
    if _file_digest(source) != source_digest:
        raise ValueError("release source Seed changed during packaging")
    with sqlite3.connect(f"file:{destination.resolve()}?mode=ro", uri=True) as db:
        if db.execute("SELECT version FROM meta_db_version").fetchall() != [("2.1.0",)]:
            raise ValueError("release Seed Schema version differs from 2.1.0")
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("release Seed failed SQLite integrity validation")
        if db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("release Seed has foreign-key violations")


def build_release(
    image: str,
    destination: Path,
    *,
    ubuntu_packages: Path | None,
    include_default_db: bool = False,
) -> Path:
    """Export one complete release tree without overwriting prior releases."""
    if _DIGEST.fullmatch(image) is None:
        raise ValueError("release image must be pinned as repository@sha256:<64hex>")
    resolved = _docker_image_ref(image)
    absolute = destination.absolute()
    if absolute.exists() or absolute.is_symlink():
        raise FileExistsError("refusing to overwrite existing release directory")
    if absolute.parent.is_symlink():
        raise ValueError("release parent must not be a symlink")
    absolute.parent.mkdir(parents=True, exist_ok=True)
    if ubuntu_packages is not None:
        if not ubuntu_packages.is_dir() or ubuntu_packages.is_symlink():
            raise ValueError("Ubuntu package dependency closure directory is invalid")
        packages = sorted(ubuntu_packages.glob("*.deb"))
        if not packages or any(not path.is_file() or path.is_symlink() for path in packages):
            raise ValueError("Ubuntu offline installation requires regular .deb packages")
    else:
        packages = []
    with tempfile.TemporaryDirectory(prefix=".windhub-release-", dir=absolute.parent) as temporary:
        stage = Path(temporary)
        deploy = stage / "deploy"
        for name in _FILES:
            if name != "windhub_configuration.sqlite3":
                _copy_regular(_DEPLOY / name, deploy / name)
        _prepare_release_seed(
            _DEPLOY / "windhub_configuration.sqlite3",
            deploy / "windhub_configuration.sqlite3",
        )
        presets = _copy_config_presets(
            deploy / "config-presets", include_default_db=include_default_db
        )
        if not shutil.which("docker"):
            raise RuntimeError("Docker CLI must be installed on the release builder")
        archive = stage / "images" / "wind-hub.tar"
        archive.parent.mkdir(parents=True)
        with archive.open("xb") as image_file:
            subprocess.run(
                ["docker", "save", image],
                check=True,
                stdout=image_file,
                timeout=1800,
            )
            image_file.flush()
            os.fsync(image_file.fileno())
        if archive.stat().st_size < 1024:
            raise RuntimeError("Docker save did not export a complete image")
        for package in packages:
            _copy_regular(package, stage / "ubuntu-debs" / package.name)
        files = sorted(file for file in stage.rglob("*") if file.is_file())
        entries = [
            {
                "path": file.relative_to(stage).as_posix(),
                "size": file.stat().st_size,
                "sha256": _file_digest(file),
            }
            for file in files
        ]
        manifest = {
            "schema_version": "1.0.0",
            "self_image": image,
            "image_id": resolved,
            "ubuntu_packages_included": bool(packages),
            "third_party_images_included": False,
            "files": entries,
            "config_database_presets": presets,
        }
        payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
        manifest_path = stage / "manifest.json"
        with manifest_path.open("xb") as target:
            target.write(payload)
            target.flush()
            os.fsync(target.fileno())
        # A portable checksum list allows verification before Docker is installed.
        checksum_entries = [
            *entries,
            {
                "path": "manifest.json",
                "sha256": hashlib.sha256(payload).hexdigest(),
            },
        ]
        checksums = stage / "checksums.sha256"
        with checksums.open("x", encoding="utf-8", newline="\n") as target:
            for entry in checksum_entries:
                target.write(f"{entry['sha256']}  {entry['path']}\n")
            target.flush()
            os.fsync(target.fileno())
        os.chmod(stage, 0o755)
        os.replace(stage, absolute)
    return absolute


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument(
        "--destination",
        type=Path,
        default=_ROOT / "release",
    )
    parser.add_argument(
        "--ubuntu-packages",
        type=Path,
        help="complete pre-fetched Ubuntu Docker .deb dependency closure",
    )
    parser.add_argument(
        "--include-working-db",
        "--include-default-db",
        dest="include_default_db",
        action="store_true",
        help="ship an optional initial working_db in addition to required original_db",
    )
    args = parser.parse_args()
    try:
        output = build_release(
            args.image,
            args.destination,
            ubuntu_packages=args.ubuntu_packages,
            include_default_db=args.include_default_db,
        )
    except (ValueError, FileExistsError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
        return 2
    print(f"Release: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
