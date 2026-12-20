"""隔离解释器只加载随部署包发布的计算模块，不继承外部 Python 路径。"""

import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
    from web_server.domain.services.compute import analyze

    try:
        import pyarrow as pa

        batch = pa.ipc.open_stream(sys.stdin.buffer).read_all()
        metadata = batch.schema.metadata
        if not metadata or b"parameters" not in metadata:
            raise ValueError("缺少分析参数")
        params = json.loads(metadata[b"parameters"])
        params["series"] = {"source": params.pop("source")}
        for record in batch.to_pylist():
            params["series"].setdefault(record.pop("source"), []).append(record)
        print(json.dumps(analyze(params), allow_nan=False))
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}))
