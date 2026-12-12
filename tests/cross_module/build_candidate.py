"""Build one auditable first-party INT OCI candidate from a clean Git HEAD.

No deployment, Docker prune, production image tag or Vendor modification.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]


def _run(*args: str) -> str:
    return subprocess.run(
        list(args),
        cwd=_ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=900,
    ).stdout.strip()


def build() -> tuple[str, str]:
    """Return the immutable image ID and source SHA after a real Docker build."""
    sha = _run("git", "rev-parse", "HEAD")
    assert re.fullmatch(r"[0-9a-f]{40}", sha)
    assert not _run(
        "git", "status", "--porcelain"
    ), "BLOCKED: INT image must be built from a clean committed tree"
    tag = f"windhub-int:{sha[:12]}"
    _run(
        "docker",
        "build",
        "-f",
        "deploy/Dockerfile",
        "--build-arg",
        f"WIND_HUB_SOURCE_SHA={sha}",
        "-t",
        tag,
        ".",
    )
    image_id = _run("docker", "image", "inspect", "--format", "{{.Id}}", tag)
    revision = _run(
        "docker",
        "image",
        "inspect",
        "--format",
        '{{index .Config.Labels "org.opencontainers.image.revision"}}',
        tag,
    )
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", image_id)
    assert revision == sha, "BLOCKED: image provenance label differs from Git HEAD"
    return image_id, sha


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    image_id, sha = build()
    print(f"INT_SOURCE_SHA={sha}")
    print(f"INT_IMAGE_ID={image_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
