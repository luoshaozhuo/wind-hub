"""在单个隔离 G1 网络命名空间内，仅观察第一台仿真风机的 Modbus TCP 请求。"""

import socket, time, struct, json

s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
s.settimeout(1)
deadline = time.monotonic() + 180
seen = set()
print("", flush=True)
while time.monotonic() < deadline:
    try:
        packet = s.recv(65535)
    except TimeoutError:
        continue
    stamp = time.time_ns()
    if len(packet) < 54 or packet[12:14] != b"\x08\x00" or packet[23] != 6:
        continue
    i = 14 + (packet[14] & 15) * 4
    src, dst, seq = struct.unpack_from(">HHI", packet, i)
    if dst != 15021 and src != 15021:
        continue
    data = packet[i + (packet[i + 12] >> 4) * 4 :]
    while len(data) >= 8:
        tx, proto, n, unit, fc = struct.unpack_from(">HHHBB", data)
        if proto or len(data) < 6 + n or n < 2:
            break
        frame, data = data[: 6 + n], data[6 + n :]
        if dst == 15021 and fc == 16 and len(frame) >= 13:
            register, count, size = struct.unpack_from(">HHB", frame, 8)
            identity = (packet[26:34], src, seq, frame)
            if identity not in seen and len(frame) == 13 + size and size == count * 2:
                seen.add(identity)
                print(
                    json.dumps(
                        dict(
                            time=stamp / 1e9,
                            ns=stamp,
                            connection=[packet[26:34].hex(), src, dst],
                            transaction=tx,
                            sequence=seq,
                            unit=unit,
                            function=fc,
                            register=register,
                            words=frame[13:].hex(),
                            frame=frame.hex(),
                        )
                    ),
                    flush=True,
                )
        seq += len(frame)
