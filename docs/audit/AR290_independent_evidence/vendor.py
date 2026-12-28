"""只导出请求、执行与反馈必要标识及计数。"""

import json
import sys
from pathlib import Path

r = Path(sys.argv[1])
out = Path(__file__).parent
for key in ["iec104", "modbus", "ads", "ctrl07", "ctrl08", "patched104"]:
    d = r / key
    if not (r / (key + ".rc")).exists():
        continue
    base = r / "roots" / key
    case = "iec104" if key == "patched104" else key
    if key.startswith("ctrl"):
        if key == "ctrl07":
            src = json.loads(next(base.rglob("ctrl07-execution.json")).read_text())
            result = {
                k: src[k]
                for k in [
                    "requests",
                    "generation",
                    "issued_at",
                    "same_execution_step",
                    "fifo_commands",
                    "physical_writes",
                ]
            }
            result["feedback"] = json.loads(next(base.rglob("ctrl07-fencing.json")).read_text())[
                "feedback_count"
            ]
        else:
            src = json.loads(next(base.rglob("ctrl08-ingress.json")).read_text())
            result = {
                k: src[k]
                for k in [
                    "generation",
                    "issued_at",
                    "api_finished_at",
                    "resume_requested_at",
                    "history_retained",
                    "vendor_writes_during_pause",
                    "vendor_writes_after_resume",
                    "api_code",
                ]
            }
            result.update(
                {k: len(src[k]) for k in ["target_frames", "target_request_ids", "receipts"]}
            )
    else:
        src = json.loads(next(base.rglob(f"xmod-004-{case}.json")).read_text())
        result = {
            k: src[k]
            for k in [
                "tc",
                "run_id",
                "protocol",
                "source",
                "gateway_ingress",
                "request_id",
                "command_id",
                "physical_generation_id",
                "effective_step",
                "feedback_count",
                "protocol_ack_as_execution_proof",
            ]
        }
    (out / (key + ".json")).write_text(json.dumps(result, indent=2) + "\n")
    print(key, str(result)[:110])
