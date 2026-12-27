"""保留当前失败节点的分轮分类、原始失败摘要及脱敏定位。"""

import csv, hashlib, json, sys
from pathlib import Path

root, pub = map(Path, sys.argv[1:])


def reason(node):
    for prefix, note in {
        "test_xmod_tc_004": "A 技术轮保留目标责任 RESOURCE_BUSY，正式轮与发布通过",
        "test_capacity.py": "A 同期三出口未保持新鲜，部分轮次 RPC 不可用",
        "CTRL-02": "C 未提供批准的 CTRL-02",
        "CTRL-03": "C 未提供批准的 CTRL-03",
        "CTRL-04": "C 未提供批准的 CTRL-04",
        "CTRL-05": "A high_frequency 未测得 GRID 响应",
        "CTRL-06": "A rising_rocof 未测得 GRID 响应",
        "ctrl07": "C 缺 Commander 审计链",
        "ctrl08": "A 恢复后出现六个同目标新请求，旧身份执行未证",
        "deployment_modes": "D 缺独立 Docker Engine",
        "energy_manager_loop": "A 单机命令 FAILED，DEVICE_REJECTED",
        "full_chain_fault": "A 故障期完整性不达标，参见 faults.tsv 与报告",
        "test_recovery": "A 配置恢复 DEGRADED/3",
        "scenario_matrix": "C 缺正式场景供给",
        "test_soak": "A 长稳缺同期三出口新鲜证据",
        "test_storage_levels": "A 未证明指定级别物理身份、时标、值和质量",
        "test_storage_quality": "A 未获得 NOT_COLLECTED 持久化证据",
    }.items():
        if prefix in node:
            return note
    raise ValueError(node)


with (pub / "causes.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t")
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
