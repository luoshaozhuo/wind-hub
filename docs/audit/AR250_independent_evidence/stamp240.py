from pathlib import Path
import subprocess, pytest, os, select


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_call(item):
    if "test_ctrl08_paused_gateway" not in item.nodeid:
        yield
        return
    conf = item.funcargs["live_e2e"]
    target = conf["gateway_g1"]["container"]
    project = conf["business_project"]
    directory = item.funcargs["evidence_dir"]
    assert (
        subprocess.check_output(
            [
                "docker",
                "inspect",
                "-f",
                '{{index .Config.Labels "com.docker.compose.project"}}',
                target,
            ],
            text=True,
        ).strip()
        == project
    )
    tag = "ar250-stamp-" + str(os.getpid())
    with (
        (Path(__file__).parent / "fc16.py").open("rb") as code,
        (directory / "stamp.jsonl").open("xb") as dst,
    ):
        cmd = [
            "docker",
            "run",
            "--rm",
            "-i",
            "--name",
            tag,
            "--network",
            "container:" + target,
            "--user",
            "0",
            "--cap-drop",
            "ALL",
            "--cap-add",
            "NET_RAW",
            "--entrypoint",
            "python",
            "windhub-int:ar250-locked",
            "-",
        ]
        proc = subprocess.Popen(cmd, stdin=code, stdout=dst)
        try:
            import time

            for _ in range(100):
                if dst.tell() >= 1:
                    break
                time.sleep(0.1)
            assert dst.tell() >= 1 and proc.poll() is None
            yield
        finally:
            if proc.poll() is None:
                subprocess.run(
                    ["docker", "stop", "-t", "1", tag], stdout=subprocess.DEVNULL
                )
            proc.wait(timeout=10)
