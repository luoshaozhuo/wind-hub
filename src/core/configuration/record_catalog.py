"""按风场隔离的运行记录发布快照。只有配置发布端可写。"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from pydantic import Field as Bound

from core.configuration.run_records import Field, Layout

SCHEMAS = {
    "energy-manager": (
        "input_roles:B** input_offsets:i** p_target:d q_target:d mode:I state:d* "
        "p_allocation:d* q_allocation:d* dispatch_offsets:i* "
        "dispatch_results:B* compute_us:I "
        "wake_ns:q snapshot_start_ns:q snapshot_end_ns:q execute_start_ns:q execute_end_ns:q "
        "snapshot_unavailable:B slot_index:q skipped_before:I due_ns:q input_count:I nil_count:I "
        "reason:I command_count:I"
    ),
    "commander": (
        "parent_record_id:q request_id:q received_us:q count:I succeeded:I failed:I "
        "expired:I unknown:I first_send_us:q last_send_us:q first_reply_us:q last_reply_us:q "
        "command_id:q* device_index:I* axis:B* value:d* deadline_us:q* sent_us:q* "
        "response_us:q* result:B* error_code:i*"
    ),
    "data-generator": "step:q model_us:q devices:I installed:I* overwritten:I elapsed_us:I",
    "energy-evaluator": (
        "event_id:q from_us:q to_us:q device_index:I score:d " "sample_count:I result:B"
    ),
    "sink": "source:I destination:I count:I result:B elapsed_us:I",
    "web-server": "actor:q action:I object_id:q request_digest:B* result:B elapsed_us:I",
}
MODULES = {
    "energy-manager": 1,
    "commander": 2,
    "data-generator": 3,
    "energy-evaluator": 4,
    "sink": 5,
    "web-server": 6,
}


class Task(BaseModel):
    """任务与设备排列分离，当前布局由配置服务发布。"""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    role: str
    task: int = Bound(ge=1, lt=2**31)
    enabled: bool = False
    store: bool = False
    limit: int = Bound(default=3000, gt=0, le=1000000)
    capacity: int = Bound(default=33554432, gt=0, le=1073741824)
    ttl: int = Bound(default=600, gt=0, le=86400)
    keep_days: int = Bound(default=1095, ge=1, le=36500)
    devices: tuple[str, ...] = ()
    revision: str = Bound(min_length=1)
    axes: dict[str, int] = {}
    points: tuple[str, ...] = ()

    def layout(self) -> Layout:
        n = 256
        if len(set(self.points)) != len(self.points) or (
            self.role == "energy-manager" and len(self.points) > 256
        ):
            raise ValueError("测点字典无效")
        if len(self.devices) > n:
            raise ValueError("单任务设备数超过上限")
        if self.role not in MODULES or any(not 0 <= i <= 255 for i in self.axes.values()):
            raise ValueError("模块或控制轴无效")
        fields = []
        for spec in SCHEMAS[self.role].split():
            name, fmt = spec.split(":")
            shape: tuple[int, ...] = ()
            if fmt.endswith("**"):
                shape = (n + 1, 32)
            elif fmt.endswith("*"):
                shape = (
                    (2 * n,)
                    if self.role == "commander"
                    else (
                        {
                            "state": 256,
                            "request_digest": 32,
                            "dispatch_results": 2 * n,
                            "dispatch_offsets": 2 * n,
                        }.get(name, n),
                    )
                )
            fields.append(Field(name, fmt[0], shape))
        # 布局上限不随设备排列变化。
        return Layout(
            MODULES[self.role],
            self.task,
            tuple(fields),
            self.devices,
            json.dumps([self.revision, self.axes, self.points], sort_keys=True),
        )


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    farm: str
    tasks: tuple[Task, ...]

    def validate_tasks(self) -> None:
        if not re.fullmatch("[a-zA-Z0-9_-]{1,48}", self.farm) or len(
            {x.role for x in self.tasks}
        ) != len(self.tasks):
            raise ValueError("风场或角色重复")
        for task in self.tasks:
            if task.limit < 3 or task.layout().reservation * 3 > task.capacity:
                raise ValueError("容量不足")

    @classmethod
    def load(cls, root: Path) -> Catalog:
        value = cls.model_validate_json((root / "tasks.json").read_bytes())
        value.validate_tasks()
        return value


def history(root: Path, key: tuple[int, int, int, int]) -> Layout:
    """以完整身份取历史定义，禁止用当前配置解释旧值。"""
    item = json.loads((root / ("layout-" + "-".join(map(str, key)) + ".json")).read_bytes())
    fields = tuple(Field(x["name"], x["kind"], tuple(x["shape"])) for x in item["fields"])
    layout = Layout(item["module"], item["task"], fields, tuple(item["devices"]), item["revision"])
    if layout.key != key:
        raise ValueError("历史身份不一致")
    return layout


def publish(root: Path, catalog: Catalog) -> None:
    """先原子创建不可变历史，最后替换任务指针。"""
    catalog.validate_tasks()
    root.mkdir(exist_ok=True, parents=True)
    if (root / "tasks.json").exists() and Catalog.load(root).farm != catalog.farm:
        raise ValueError("禁止跨场复用")
    for task in catalog.tasks:
        layout = task.layout()
        target = root / ("layout-" + "-".join(map(str, layout.key)) + ".json")
        with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
            tmp = Path(f.name)
            f.write(json.dumps(asdict(layout)).encode())
        try:
            os.link(tmp, target)
        except FileExistsError:
            if history(root, layout.key) != layout:
                raise ValueError("历史定义冲突") from None
        finally:
            tmp.unlink(missing_ok=True)
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as f:
        f.write(catalog.model_dump_json().encode())
        tmp = Path(f.name)
    os.replace(tmp, root / "tasks.json")
