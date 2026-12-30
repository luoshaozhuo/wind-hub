import socket, json, time

keys = [
    f"windhub:simulation:collector:WTG_SIM{i:02d}:{point}"
    for i in range(1, 11)
    for point in [
        "sim_active_power__wtg_sim",
        "sim_active_power_setpoint__wtg_sim",
        "sim_demand_feedback",
        "sim_q_feedback",
    ]
]
s = socket.create_connection(("redis", 6379), timeout=3)
f = s.makefile("rb")
req = ("MGET " + " ".join(keys) + "\r\n").encode()
base = time.monotonic()
for n in range(3160):
    time.sleep(max(0, base + n * 0.2 - time.monotonic()))
    a = time.time_ns()
    s.sendall(req)
    assert f.readline() == b"*40\r\n"
    rows = []
    for k in keys:
        l = f.readline()
        assert l.startswith(b"$")
        size = int(l[1:])
        if size == -1:
            rows.append(None)
            continue
        o = json.loads(f.read(size))
        assert f.read(2) == b"\r\n"
        assert k.endswith(o["device_id"] + ":" + o["point_id"])
        rows.append([o[k] for k in ["sample_time", "batch_id", "quality", "value"]])
    print(a, time.time_ns(), json.dumps(rows, separators=(",", ":")), flush=True)
