"""用私有、固定本机映射的 TDengine 执行门禁，例如 python -m scripts.storage_fixture
python scripts/ci_gate.py module --module storage_service --part all --record /外部/modules.json。
宿主须提供同版 taosdump、客户端库和 WIND_HUB_TEST_TDENGINE_PASSWORD。
"""

import base64
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from uuid import uuid4

VERSION = "3.3.6.13"


def _run(*args: str) -> str:
    return subprocess.check_output(args, timeout=90, text=True, stderr=subprocess.STDOUT).strip()


def _ready(container: str, endpoint: str, password: str) -> None:
    if _run("docker", "port", container, "6041/tcp") != endpoint:
        raise RuntimeError("TDengine endpoint changed")
    auth = base64.b64encode(f"root:{password}".encode()).decode()
    request = urllib.request.Request(
        f"http://{endpoint}/rest/sql",
        b"SELECT SERVER_VERSION()",
        {"Authorization": "Basic " + auth},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(45):
        try:
            with opener.open(request, timeout=2) as response:
                result = json.load(response)
            if result.get("code") == 0 and result["data"][0][0] == VERSION:
                print(container, endpoint, VERSION, "ready", flush=True)
                return
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError("TDengine REST readiness or version mismatch")


def main() -> int:
    if len(sys.argv) < 2:
        raise ValueError(__doc__)
    password = os.environ["WIND_HUB_TEST_TDENGINE_PASSWORD"]
    version = _run("taosdump", "-V")
    print(version, flush=True)
    if f"taosdump version: {VERSION}" not in version.splitlines():
        raise RuntimeError("taosdump version mismatch")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        endpoint = f"127.0.0.1:{sock.getsockname()[1]}"
    name = "wh-td-" + uuid4().hex
    cid = _run(
        "docker",
        "run",
        "--rm",
        "-d",
        "--pull=never",
        "--name",
        name,
        "--label",
        "windhub.d2.disposable=true",
        "-p",
        endpoint + ":6041",
        f"tdengine/tdengine:{VERSION}",
    ).splitlines()[-1]
    try:
        _ready(cid, endpoint, password)
        _run("docker", "restart", cid)
        _ready(cid, endpoint, password)
        env = dict(
            os.environ,
            WIND_HUB_TEST_TDENGINE_ENDPOINT=endpoint,
            WIND_HUB_TEST_TDENGINE_CONTAINER=name,
            WIND_HUB_TEST_TDENGINE_WIDE_PROBE="1",
            WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY="1",
            WIND_HUB_TEST_TDENGINE_WIDE_RESTART="1",
        )
        return subprocess.run(sys.argv[1:], env=env, check=False).returncode
    finally:
        _run("docker", "rm", "-fv", cid)


if __name__ == "__main__":
    raise SystemExit(main())
