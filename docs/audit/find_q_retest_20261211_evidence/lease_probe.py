"""Phase-3 supplementary probe: concurrent generations, partial stop, lease release.

Read/drive evidence only: starts/stops real DG generations exactly as the tests
do, observes real Gateway G2 device state via DG GetDevice, and reports lease
release evidence. No production code touched.
"""
from __future__ import annotations

import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

import grpc  # noqa: E402
from contracts import common_pb2 as common  # noqa: E402
from contracts import data_generator_pb2 as dg  # noqa: E402
from contracts import data_generator_pb2_grpc as dg_rpc  # noqa: E402

GEN = os.environ["WIND_HUB_INT_GENERATOR_TOKEN"]
MD = (("authorization", f"Bearer {GEN}"),)
SCEN = {
    "modbus": "data-generator-sim:wind-plant-physical",
    "iec104": "data-generator-sim:wind-plant-iec104",
    "ads": "data-generator-sim:wind-plant-ads",
}
DEV = {"modbus": "WTG_SIM01", "iec104": "WTG_I104_SIM", "ads": "WTG_ADS_SIM"}
EVID = {}


def api():
    channel = grpc.insecure_channel("127.0.0.1:53061")
    return channel, dg_rpc.DataGeneratorServiceStub(channel)


def start(proto):
    ch, stub = api()
    try:
        r = stub.StartGeneration(dg.StartGenerationRequest(scenario_id=SCEN[proto]), metadata=MD, timeout=20)
        return proto, r.accepted, r.generation_id, getattr(r, "message", "")
    finally:
        ch.close()


def stop(proto, gid):
    ch, stub = api()
    try:
        r = stub.StopGeneration(dg.StopGenerationRequest(generation_id=gid), metadata=MD, timeout=25)
        return proto, r.accepted
    finally:
        ch.close()


def get_generation(proto):
    ch, stub = api()
    try:
        g = stub.GetGeneration(common.ObjectId(id=SCEN[proto]), metadata=MD, timeout=15)
        gen = g.generation
        return proto, gen.generation_id, gen.desired_state, gen.actual_state
    except grpc.RpcError as exc:
        return proto, "", "", f"RPC:{exc.code()}"
    finally:
        ch.close()


def device_state(proto):
    ch, stub = api()
    try:
        d = stub.GetDevice(common.ObjectId(id=DEV[proto]), metadata=MD, timeout=15)
        # report last output evidence on the device if present
        return proto, str(d)[:400]
    except grpc.RpcError as exc:
        return proto, f"RPC:{exc.code()}"
    finally:
        ch.close()


def main() -> None:
    # 1) three disjoint generations concurrently
    with ThreadPoolExecutor(max_workers=3) as pool:
        started = dict((p, (ok, gid, msg)) for p, ok, gid, msg in pool.map(start, SCEN))
    for proto, (ok, gid, msg) in started.items():
        print(f"CONCURRENT_START {proto} accepted={ok} gen={gid} msg={msg[:120]}")
    assert all(ok for ok, _, _ in started.values()), "concurrent start must all be accepted"
    gids = {p: gid for p, (_, gid, _) in started.items()}

    time.sleep(6)
    for proto in SCEN:
        print("RUNNING_STATE", get_generation(proto))

    # 2) stop ONLY iec104; the other two must keep running
    print("STOP_ONE", stop("iec104", gids["iec104"]))
    time.sleep(6)
    for proto in ("modbus", "ads"):
        print("AFTER_STOP_ONE", get_generation(proto))
    print("AFTER_STOP_ONE", get_generation("iec104"))
    for proto in ("modbus", "ads"):
        print("DEVICE_AFTER_STOP_ONE", device_state(proto))

    # 3) restart the stopped one concurrently with the others still running
    restarted = start("iec104")
    print("RESTART", restarted)
    if restarted[1]:
        gids["iec104"] = restarted[2]
    time.sleep(3)
    for proto in ("modbus", "ads"):
        print("DEVICE_COEXIST", device_state(proto))

    # 4) stop all (by tracked gid); verify ownership release via fresh starts
    for proto, gid in gids.items():
        print("STOP_ALL", stop(proto, gid))
    time.sleep(6)
    for proto in SCEN:
        ok2 = start(proto)
        print("RELEASE_VERIFY", ok2[0], ok2[1], ok2[3][:100])
        if ok2[1]:
            print("CLEAN_STOP", stop(proto, ok2[2]))
    print("PROBE_DONE")


if __name__ == "__main__":
    main()
