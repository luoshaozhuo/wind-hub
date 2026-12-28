"""退出时原子保存普通历史记录。只在有空闲额度时读取下一条。"""

import hashlib
import json
import os
import tempfile
import time
from collections.abc import Iterable, Iterator
from pathlib import Path
from struct import Struct
from typing import BinaryIO

from sink_service.application.history_buffer import Record

_HEADER = Struct("!QQ32s")
_FRAME = Struct("!II32s")


class HistorySnapshot:
    """一个冻结目标一份文件。游标仅存在内存，崩溃后可能重复读取。"""

    @staticmethod
    def location(root: Path, delivery: str) -> Path:
        return root / ("history-" + hashlib.sha256(delivery.encode()).hexdigest() + ".bin")

    @staticmethod
    def occupied(path: Path) -> int:
        """同一绑定的有效快照、临时副本和隔离文件共用磁盘额度。"""
        return sum(p.stat().st_size for p in path.parent.glob(path.name + "*"))

    def __init__(self, root: Path, delivery: str, binding: str, limit: int) -> None:
        self.path = self.location(root, delivery)
        self.binding = binding
        self.limit = limit
        self.offset = 0
        self.pending = 0
        self.exhausted = False

    def _read(self, stream: BinaryIO) -> Record | None:
        raw = stream.read(_FRAME.size)
        if not raw:
            return None
        if len(raw) != _FRAME.size:
            raise ValueError("snapshot truncated")
        head, length, checksum = _FRAME.unpack(raw)
        if not 0 < head <= 16384 or not 0 < length <= 131072:
            raise ValueError("snapshot record length invalid")
        metadata = stream.read(head)
        payload = stream.read(length)
        if len(payload) != length or hashlib.sha256(metadata + payload).digest() != checksum:
            raise ValueError("snapshot checksum mismatch")
        scope, key, stripe, event, device, sample, points, status = json.loads(metadata)
        if status not in ("UNSENT", "UNCONFIRMED"):
            raise ValueError("unknown snapshot delivery state")
        if scope != self.binding:
            raise ValueError("snapshot source or target changed")
        return Record(
            bytes.fromhex(key),
            stripe,
            payload,
            event,
            device,
            sample,
            points,
            status == "UNCONFIRMED",
        )

    def _remaining(self, *, prefetch: bool = False) -> Iterator[Record]:
        if not self.path.exists():
            return
        with self.path.open("rb") as src:
            if os.fstat(src.fileno()).st_size > self.limit:
                raise ValueError("snapshot exceeds budget")
            raw = src.read(_HEADER.size)
            if len(raw) != _HEADER.size:
                raise ValueError("snapshot header truncated")
            length, count, digest = _HEADER.unpack(raw)
            if (
                length != os.fstat(src.fileno()).st_size
                or not count
                or digest != hashlib.sha256(raw[:16] + self.binding.encode()).digest()
            ):
                raise ValueError("snapshot size or binding changed")
            src.seek(self.offset or _HEADER.size)
            total = 0
            while (item := self._read(src)) is not None:
                total += 1
                if prefetch:
                    self.pending = src.tell()
                yield item
            if not self.offset and total != count:
                raise ValueError("snapshot count mismatch")

    def peek(self) -> Record | None:
        if self.exhausted:
            return None
        # 完整校验后才允许首条发送，发现截断时原文件留待核查。
        if not self.offset:
            for _ in self._remaining():
                pass
        item = next(self._remaining(prefetch=True), None)
        if item is None:
            self.path.unlink(missing_ok=True)
            self.exhausted = True
        return item

    def advance(self) -> None:
        self.offset = self.pending

    def save(self, items: Iterable[Record], deadline: float) -> None:
        """临时文件和旧文件共同占用额度，失败时旧文件不变。"""
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        existing = self.occupied(self.path)
        seen: dict[tuple[str, str], bytes] = {}
        fd, name = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name + ".")
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(bytes(_HEADER.size))
                for records in (self._remaining(), items):
                    for r in records:
                        if time.monotonic() >= deadline:
                            raise TimeoutError("history snapshot deadline")
                        head = json.dumps(
                            [
                                self.binding,
                                r.key.hex(),
                                r.stripe,
                                r.event,
                                r.device,
                                r.sample,
                                r.points,
                                "UNCONFIRMED" if r.unconfirmed else "UNSENT",
                            ],
                            separators=(",", ":"),
                        ).encode()
                        digest = hashlib.sha256(head + r.payload).digest()
                        identity = (r.device, r.sample)
                        if identity in seen:
                            if seen[identity] != digest:
                                raise ValueError("conflicting history snapshot record")
                            continue
                        seen[identity] = digest
                        if (
                            len(head) > 16384
                            or existing + out.tell() + _FRAME.size + len(head) + len(r.payload)
                            > self.limit
                        ):
                            raise OSError("history snapshot limit reached")
                        out.write(_FRAME.pack(len(head), len(r.payload), digest))
                        out.write(head)
                        out.write(r.payload)
                length = out.tell()
                head_bytes = length.to_bytes(8, "big") + len(seen).to_bytes(8, "big")
                out.seek(0)
                out.write(
                    _HEADER.pack(
                        length,
                        len(seen),
                        hashlib.sha256(head_bytes + self.binding.encode()).digest(),
                    )
                )
                out.flush()
                os.fsync(out.fileno())
            # 刷盘可能耗尽剩余时间，在替换或删除旧文件前重新核验。
            if time.monotonic() >= deadline:
                raise TimeoutError("history snapshot deadline")
            if seen:
                os.replace(name, self.path)
            else:
                self.path.unlink(missing_ok=True)
            directory = os.open(self.path.parent, os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            Path(name).unlink(missing_ok=True)
