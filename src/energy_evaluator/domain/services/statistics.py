"""逐对象累计，按计量边界合并区间并保留缺证状态。"""

from collections import defaultdict
from collections.abc import Iterable

type Piece = tuple[int, int, float, float, str]


class Statistics:
    def __init__(self, metrics: Iterable[str], group_by: str) -> None:
        self.group_by = group_by
        self.units = {
            "violation_energy_kwh": "kWh",
            "duration_s": "s",
            "actual_energy_kwh": "kWh",
            "positive_deviation_kwh": "kWh",
            "negative_deviation_kwh": "kWh",
            "above_band_kwh": "kWh",
            "below_band_kwh": "kWh",
            "assessed_energy_kwh": "kWh",
        }
        self.requested = set(metrics) or {"pass_rate"}
        if group_by not in {"OBJECT", "RULE", "BATCH", "PERIOD", "ALL"} or (
            self.requested - self.units.keys() - {"pass_rate"}
        ):
            raise ValueError("不支持的统计口径")
        self.ends: dict[tuple[str, str], int] = {}
        self.sums: dict[tuple[str, str], float] = defaultdict(float)
        self.missing: set[tuple[str, str]] = set()
        self.spans: dict[str, tuple[int, int]] = {}
        self.intervals: dict[tuple[str, str, str], list[tuple[int, int, float, float, str]]] = (
            defaultdict(list)
        )
        self.totals = self.requested - {"pass_rate", "duration_s", "violation_energy_kwh"}
        self.counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])

    def needs_intervals(self, algorithm: str) -> bool:
        return (
            bool(self.requested & {"duration_s", "violation_energy_kwh"})
            and algorithm == "continuous"
        )

    def observe(
        self,
        object_id: str,
        start_us: int,
        end_us: int,
        batch_id: str,
        verdict: str,
        rule: str,
        algorithm: str,
        meter: str,
        evidence: Iterable[Piece],
        values: dict[str, tuple[float, str]],
    ) -> None:
        group_by = self.group_by
        key = {
            "OBJECT": object_id,
            "RULE": rule,
            "BATCH": batch_id,
            "ALL": "ALL",
            "PERIOD": f"{start_us}/{end_us}",
        }[group_by]
        if group_by == "PERIOD":
            self.spans[key] = (start_us, end_us)
        bucket = self.counts[key]
        if self.needs_intervals(algorithm):
            boundary = meter
            identity = (key, object_id, boundary)
            pieces = self.intervals[identity]
            pieces.extend(evidence)
            if verdict == "INCOMPLETE":
                self.missing.add((key, "violation_energy_kwh"))
        if self.totals:
            metering_key = (key, object_id)
            if self.ends.get(metering_key, start_us) > start_us:
                for name in self.totals:
                    self.missing.add((key, name))
            self.ends[metering_key] = end_us
            for name in self.totals:
                value, unit = values.get(name, (None, ""))
                if value is None or unit != self.units[name]:
                    self.missing.add((key, name))
                else:
                    self.sums[key, name] += value
        bucket[0] += int(verdict == "PASS")
        bucket[1] += int(verdict in {"PASS", "FAIL"})
        bucket[2] += int(verdict == "INCOMPLETE")
        bucket[3] += int(verdict == "EXEMPT")

    def finish(self) -> None:
        for (group, _, _), pieces in self.intervals.items():
            stop = None
            duration = 0
            energy = 0.0
            last_kwh = 0.0
            previous_meter = ""
            for a, b, first_kwh, end_kwh, meter in sorted(pieces):
                if stop is None or a >= stop:
                    duration += b - a
                    energy += end_kwh - first_kwh
                else:
                    if previous_meter != meter:
                        self.missing.add((group, "violation_energy_kwh"))
                    if b <= stop:
                        continue
                    duration += b - stop
                    energy += end_kwh - last_kwh
                stop, last_kwh, previous_meter = b, end_kwh, meter
            self.sums[group, "duration_s"] += duration / 1_000_000
            self.sums[group, "violation_energy_kwh"] += energy

    @staticmethod
    def rate(passed: int, total: int) -> float | None:
        return passed / total if total else None
