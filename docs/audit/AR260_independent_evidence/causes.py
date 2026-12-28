"""按实际失败阶段区分供给、环境和运行时证据，保留原始摘要。"""

import csv, hashlib, json, sys
from pathlib import Path

root, pub = map(Path, sys.argv[1:])


def reason(node):
    detail = " ".join(e["detail"] for e in a["events"][node])
    for prefix, note in {
        "test_automatic_feedback": "C 测试移动派发时间但未移动应答时间，仍在反馈期内",
        "test_xmod_tc_004": "A G1 之后请求未结清，按原始记录核查路由和接纳",
        "test_capacity": "A 三出口无同时样本，Redis 观测均空",
        "test_control_matrix": "C 缺批准的控制工况",
        "test_scenario_matrix": "C 缺批准的现场工况",
        "test_deployment_modes": "D 无第二独立 Docker Engine",
        "test_ctrl07": "A OEM 请求未结清，未取得完整审计序列",
        "test_ctrl09": "A Commander 请求未结清，NOT_FOUND",
        "test_real_dcems_command": "A G1 转发后 Commander 请求 NOT_FOUND",
        "test_full_chain_fault": "A NATS 超过20ms共71槽，TDengine超出67槽",
        "test_soak": "A 同期厂商、Redis、TDengine、RPC 新鲜证据不完整",
        "test_storage_levels": "A 物理列时间、身份、值与质量联合条件未证",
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
