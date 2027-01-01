"""Build one auditable first-party INT OCI candidate from a clean Git HEAD.

No deployment, Docker prune, production image tag or Vendor modification.
"""

from __future__ import annotations

import argparse
import os
import re
import secrets
import subprocess
import tempfile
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


def build() -> tuple[str, str, str]:
    """Return the immutable image ID, source SHA and isolated build tag."""
    sha = _run("git", "rev-parse", "HEAD")
    assert re.fullmatch(r"[0-9a-f]{40}", sha)
    assert not _run(
        "git", "status", "--porcelain"
    ), "BLOCKED: INT image must be built from a clean committed tree"
    tag = f"windhub-int:{sha[:12]}-{secrets.token_hex(6)}"
    with tempfile.TemporaryDirectory(prefix="windhub-build-") as tmp:
        recipe = "deploy/Dockerfile"
        extra: list[str] = []
        wheels = os.environ.get("WIND_HUB_QUALIFICATION_WHEELS")
        if wheels:
            # 仅替换依赖下载来源，保留生产配方、锁文件哈希校验及实际源码构建。
            path = Path(wheels).resolve(strict=True)
            if not path.is_dir() or any(
                f.is_symlink() or not f.is_file() or f.suffix != ".whl" for f in path.iterdir()
            ):
                raise ValueError("dedicated wheel directory required")
            original = (_ROOT / recipe).read_text()
            install = "python -m pip install --require-hashes"
            if original.count(install) != 1:
                raise ValueError("unrecognized locked install step")
            local = Path(tmp) / "Dockerfile"
            local.write_text(
                original.replace(
                    install,
                    "--mount=type=bind,from=wh-wheels,target=/wheels "
                    "python -m pip install --no-index --find-links=/wheels --require-hashes",
                )
            )
            recipe = str(local)
            extra = ["--build-context", f"wh-wheels={path}"]
        _run(
            "docker",
            "build",
            *extra,
            "-f",
            recipe,
            "--build-arg",
            f"WIND_HUB_SOURCE_SHA={sha}",
            "-t",
            tag,
            ".",
        )
    if _run("git", "rev-parse", "HEAD") != sha or _run("git", "status", "--porcelain"):
        raise RuntimeError("candidate changed during build")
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
    return image_id, sha, tag


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    image_id, sha, tag = build()
    print(f"INT_IMAGE_TAG={tag}")
    print(f"INT_SOURCE_SHA={sha}")
    print(f"INT_IMAGE_ID={image_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
