"""隔离厂商场的 G1 Modbus 入口和独立读取取证。"""

import math
import os
import struct
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any


def gateway_frames(config: dict[str, Any]) -> list[dict[str, Any]]:
    """按工程、厂商地址和 TCP 会话核对旁路记录，仅接受完整的单个 ADU。"""
    root = os.environ.get("WIND_HUB_G1_TRACE_DIR")
    assert root, "BLOCKED: missing WIND_HUB_G1_TRACE_DIR"
    project = config["business_project"]
    assert Path(project).name == project and project
    path = Path(root) / f"{project}-gateway_g1.trace"
    assert path.is_file() and not path.is_symlink(), f"BLOCKED: missing {path.name}"
    client = config["dcems"]["plant_ip"]
    result = []
    pending: dict[tuple[str, str, str, bytes], tuple[int, int, int]] = {}
    seen: set[tuple[str, ...]] = set()
    with path.open() as stream:
        for line in stream:
            if not line.endswith("\n"):
                break
            parts = line.split()
            if len(parts) != 9:
                continue
            stamp, _, src, dst, sport, dport, seq, _, raw = parts
            outbound = src == client and dport == "15021"
            if not outbound and not (dst == client and sport == "15021"):
                continue
            packet = bytes.fromhex(raw)
            if (
                len(packet) < 8
                or packet[2:4] != b"\0\0"
                or packet[6] != 1
                or len(packet) != 6 + int.from_bytes(packet[4:6], "big")
            ):
                continue
            token = (src, dst, sport, dport, seq, raw)
            if token in seen:
                continue
            seen.add(token)
            ns = int(stamp)
            fn = packet[7]
            if outbound:
                if fn == 16 and len(packet) == 17 and packet[10:13] == b"\x00\x02\x04":
                    result.append(
                        {
                            "time": ns / 1e9,
                            "function": 16,
                            "register": int.from_bytes(packet[8:10], "big"),
                            "words": packet[13:].hex(),
                        }
                    )
                elif fn == 3 and len(packet) == 12:
                    addr, count = struct.unpack_from(">HH", packet, 8)
                    if addr <= 41509 and addr + count >= 41511 and 2 <= count <= 125:
                        pending[src, dst, sport, packet[:2]] = (ns, addr, count)
                continue
            if fn not in (3, 131):
                continue
            request = pending.pop((dst, src, dport, packet[:2]), None)
            if not request:
                continue
            sent, addr, count = request
            value = None
            if (
                sent <= ns < sent + 3_000_000_000
                and fn == 3
                and len(packet) == 9 + 2 * count
                and packet[8] == count * 2
            ):
                kw = struct.unpack_from(">f", packet, 9 + 2 * (41509 - addr))[0]
                if math.isfinite(kw):
                    value = kw * 1000
            # 末次为异常应答时，不能退用前一条正常值。
            result.append(
                {
                    "time": ns / 1e9,
                    "sent": sent / 1e9,
                    "function": 3,
                    "register": 41509,
                    "value": value,
                }
            )
    return result


def live_reads(
    config: dict[str, Any], sources: list[dict[str, Any]], since: datetime, checked: datetime
) -> list[dict[str, Any]]:
    """只将当代真实分发与厂商读应答匹配，不用报文到达时间刷新源时标。"""
    dcems = config["dcems"]
    assert dcems["device_id"] == "d10001" and dcems["measurement_point_id"] == "emsPowAct"
    reads = [
        r
        for r in gateway_frames(config)
        if r["function"] == 3 and since.timestamp() <= r["sent"] <= r["time"] <= checked.timestamp()
    ]
    assert reads, "BLOCKED: no complete DCEMS FC03 read after recovery"
    latest = reads[-1]
    assert latest["value"] is not None, "DCEMS invalid FC03 response"
    at = datetime.fromtimestamp(latest["time"], UTC)
    matches = [
        s
        for s in sources
        if s["device_id"] == dcems["source_device_id"]
        and s["point_id"] == dcems["source_point_id"]
        and s["quality"] == "GOOD"
        and since <= s["time"] <= at
        and at - s["time"] < timedelta(milliseconds=500)
        and struct.pack(">f", struct.unpack(">f", struct.pack(">f", s["value"]))[0] / 1000)
        == struct.pack(">f", latest["value"] / 1000)
    ]
    assert matches, "DCEMS latest FC03 response not matched to fresh DG delivery"
    return [
        {
            "time": min(s["time"] for s in matches),
            "wire": at.isoformat(),
            "value": latest["value"],
            "candidates": len(matches),
        }
    ]
