"""按 AR470 独立回读的终态、安装及采样时间重新分类。仅诊断，禁止替代正式跟踪裁决。"""

import sys
from collections import Counter
from pathlib import Path


def classify(path: Path) -> Counter[str]:
    totals: Counter[str] = Counter()
    with path.open(encoding="utf-8") as stream:
        fields = next(stream).split()
        for line in stream:
            parts = line.split()
            totals["rows"] += 1
            if len(parts) != len(fields):
                totals["incomplete_chain"] += 1
                continue
            row = dict(zip(fields, parts, strict=True))
            installed = int(row["installed_ns"])
            if not installed:
                totals["no_install_time"] += 1
                continue
            totals["installed"] += 1
            stamp = int(row["feedback_us"])
            if not stamp:
                totals["no_original_hit"] += 1
                continue
            if stamp <= int(row["terminal_us"]) or stamp >= float(row["cutoff_us"]):
                raise ValueError(f"outside archived interval {row['cid']}")
            totals["original_hit"] += 1
            if stamp * 1000 < installed:
                totals["before_install"] += 1
            else:
                totals["at_or_after_install"] += 1
    return totals


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(Path(name).parent.parent.name, dict(classify(Path(name))))
