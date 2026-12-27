"""按实际失败阶段区分供给、环境和运行时证据，保留原始摘要。"""

import csv, hashlib, json, sys
from pathlib import Path

root, pub = map(Path, sys.argv[1:])


def reason(node):
    detail = " ".join(e["detail"] for e in a["events"][node])
    if "RESOURCE_BUSY" in detail:
        return "A 目标所有权保留，启动或重载被拒，后续业务断言未完成"
    for prefix, note in {
        "test_storage_operations": "C 聚合窗口样本数31超过独立查询30，需核实查询边界与采样跨度",
        "xmod_tc_001_003": "A Release 锁定目标未释放，系统独立批次通过",
        "before_write-ads": "D 与额外强杀并行争用 ADS 端口，分开复跑通过",
        "jetstream_dlq": "C 夹具未提供可写语义目录，默认 /app 权限不足，独立目录复测通过",
        "capacity.py": "A 30、100 台出口不完整，300 台 RPC DEADLINE_EXCEEDED",
        "CTRL-02": "C 未提供批准的 CTRL-02",
        "CTRL-03": "C 未提供批准的 CTRL-03",
        "CTRL-04": "C 缺批准的 CTRL-04",
        "CTRL-05": "A 独立高频 GRID 控制响应验证失败，见专项日志",
        "CTRL-06": "A 独立 RoCoF GRID 控制响应验证失败，见专项日志",
        "ctrl07": "A 两次安装后，最终独立反馈未进入断言范围",
        "ctrl08": "A 恢复后同目标仍有请求，450 kW 旧值未在模型落地，身份未全证",
        "deployment_modes": "D 无第二个独立 Docker Engine",
        "energy_manager_loop": "A D12 单机 DEVICE_REJECTED",
        "full_chain_fault": "A Redis 中断恢复采样 BAD",
        "test_recovery": "A Collector DEGRADED/3，NATS READY",
        "E2E-01": "A 同期出口 BAD",
        "scenario_matrix": "C 缺场景批准输入",
        "test_soak": "A 长稳缺三出口及 RPC 同期新鲜数据",
        "test_storage_levels": "A 协议或业务未证明物理身份、值、时标、质量",
        "test_storage_quality": "A 未获得 NOT_COLLECTED 持久化证据",
    }.items():
        if prefix in node:
            return note
    raise ValueError(node)


with (pub / "causes.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(["node", "round", "status", "class", "reason", "detail_sha256"])
    for x in sorted((root / "lockednodes").glob("*.json")):
        a = json.loads(x.read_text())
        if a["collection"]:
            continue
        for node, state in a["nodes"].items():
            if state == "PASS":
                continue
            why = reason(node)
            w.writerow(
                [
                    node,
                    x.stem,
                    state,
                    why[0],
                    why[2:],
                    hashlib.sha256(
                        "".join(e["detail"] for e in a["events"][node]).encode()
                    ).hexdigest(),
                ]
            )
