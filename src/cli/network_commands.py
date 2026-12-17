"""本机单端点 TCP 诊断。授权由管理员提供，命令参数不能扩大范围。"""

from __future__ import annotations

import asyncio
import json
import os
import stat
from ipaddress import IPv4Address, IPv6Address, ip_address
from pathlib import Path

import typer

from core.application.diagnostic import DiagnosticStatus
from core.infrastructure.diagnostic.network import tcp_probe

net = typer.Typer(help="检查明确授权的单个 TCP 端点，不判定业务就绪状态。")
_POLICY = Path("/etc/wind-hub-tcp.allow")
_POLICY_OWNER = 0
_MAX_POLICY_BYTES = 65536


def _address(value: str) -> IPv4Address | IPv6Address:
    address = ip_address(value)
    if (
        "%" in value
        or address.is_multicast
        or address.is_unspecified
        or address.is_link_local
        or (isinstance(address, IPv6Address) and address.ipv4_mapped is not None)
        or value == "255.255.255.255"
    ):
        raise ValueError("invalid target")
    return address


def _authorized(host: str, port: int) -> bool:
    """每行依次为空格分隔的有效 UID、单个 IP、端口。整份名单验证后再授权。"""
    address = _address(host)
    fd = os.open(_POLICY, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != _POLICY_OWNER
            or info.st_mode & 0o022
            or info.st_size > _MAX_POLICY_BYTES
        ):
            return False
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(_MAX_POLICY_BYTES + 1)
        if len(raw) > _MAX_POLICY_BYTES:
            return False
    finally:
        os.close(fd)
    allowed = False
    for line in raw.decode("ascii").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        uid, target, number = line.split()
        if not uid.isdecimal() or not number.isdecimal() or not 1 <= int(number) <= 65535:
            return False
        endpoint = _address(target)
        if (int(uid), endpoint, int(number)) == (os.geteuid(), address, port):
            allowed = True
    return allowed


@net.command()
def tcp(
    host: str,
    port: int,
    timeout: float = typer.Option(1.0, "--timeout"),
) -> None:
    """只连接授权的 IP 和端口。/etc/wind-hub-tcp.allow 由 root 管理，每行 UID IP PORT。"""
    try:
        if not 1 <= port <= 65535 or not 0 < timeout <= 30 or not _authorized(host, port):
            raise ValueError("not authorized")
    except (OSError, ValueError):
        typer.echo("TCP_TARGET_DENIED", err=True)
        raise typer.Exit(2) from None
    try:
        result = asyncio.run(tcp_probe(str(ip_address(host)), port, timeout=timeout))
    except KeyboardInterrupt:
        raise typer.Exit(130) from None
    typer.echo(json.dumps(result.to_dict(), ensure_ascii=False))
    if result.status != DiagnosticStatus.PASS:
        raise typer.Exit(3)
