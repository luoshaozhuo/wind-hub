"""Read-only scope gate before merging the long-lived DCEMS branch into main.

A conflict-free merge-tree is not evidence that unrelated production changes
have been reviewed. This command never merges, rebases or modifies the index.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

DCEMS_DIRS = (
    "tests/third_party/dc_ems/",
    "tests/third_party/dc-ems/",
    "docs/audit/dcems_",
    "docs/design/DCEMS_",
)
OTHER_AREAS = (
    "src/storage_service/",
    "src/sink_service/",
    "configs/templates/sinks/",
)
MERGE_SCOPE_BLOCKED = "BLOCKED_SCOPE_APPROVAL"
SHARED_INFRA = (
    "src/core/",
    "src/cli/",
    "src/configuration_service/",
    "src/data_generator/",
    "src/industrial_gateway/",
)
OTHER_TESTS = ("tests/",)
OTHER_DOCS = ("docs/",)
VENDOR = ("third_party/",)


def _non_dcems_category(path: str) -> str:
    """Categorize review ownership; categorization is never approval."""
    if path.startswith(OTHER_AREAS):
        return "unrelated_production"
    if path.startswith(SHARED_INFRA):
        return "shared_production"
    if path.startswith(VENDOR):
        return "third_party"
    if path.startswith(OTHER_TESTS):
        return "other_tests"
    if path.startswith(OTHER_DOCS):
        return "other_docs"
    return "other_unclassified"


def classify_paths(paths: list[str]) -> dict[str, object]:
    """Keep all out-of-scope changes visible; never silently exclude them."""
    unique = sorted(set(paths))
    dcems = [name for name in unique if name.startswith(DCEMS_DIRS)]
    external = [name for name in unique if name not in dcems]
    high_risk = [name for name in external if name.startswith(OTHER_AREAS)]
    categories: dict[str, list[str]] = {}
    for name in external:
        categories.setdefault(_non_dcems_category(name), []).append(name)
    return {
        "status": "DCEMS_ONLY" if not external else MERGE_SCOPE_BLOCKED,
        "review_categories": categories,
        "independent_release_gates_required": sorted(
            {
                "sink"
                if name.startswith("src/sink_service/")
                else "storage"
                if name.startswith("src/storage_service/")
                else "kafka_config"
                for name in high_risk
            }
        ),
        "dcems_paths": dcems,
        "requires_explicit_approval": external,
        "high_risk_non_dcems": high_risk,
        "count_total": len(unique),
        "count_non_dcems": len(external),
        "merge_executed": False,
    }


def git_paths(base: str, head: str) -> list[str]:
    """Resolve merge-base then list the entire staged change envelope."""
    common = subprocess.run(
        ["git", "merge-base", base, head],
        capture_output=True,
        check=True,
        text=True,
        timeout=20,
    ).stdout.strip()
    if not common:
        raise ValueError("git merge-base returned no common ancestor")
    change = subprocess.run(
        ["git", "diff", "--name-only", "-z", common, head],
        capture_output=True,
        check=True,
        timeout=30,
    )
    return [part.decode("utf-8") for part in change.stdout.split(b"\0") if part]


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit DCEMS branch merge scope")
    parser.add_argument("--main", default="origin/main")
    parser.add_argument("--branch", default="HEAD")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = classify_paths(git_paths(args.main, args.branch))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"{result['status']}: "
        f"{result['count_non_dcems']} out-of-scope files need explicit disposition"
    )
    if result["status"] != "DCEMS_ONLY":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
