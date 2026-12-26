"""D2: isolated native TDengine wide-row capability probes.

Run against a dedicated disposable TDengine 3.3.6.13 instance using the
existing WIND_HUB_TEST_TDENGINE_* environment. No production adapter is
exercised; these probes establish native capabilities, not system acceptance.
"""

from __future__ import annotations

import json
import os
import random
import statistics
import subprocess
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from importlib.metadata import version
from threading import Event, Thread
from typing import Any

import pytest

pytestmark = [pytest.mark.module, pytest.mark.real_service]

_POINT_COUNT = 500
_QUALITY = bytes([0x55] * 125)


@dataclass(frozen=True)
class Probe:
    """A disposable database and its native driver connection."""

    driver: Any
    connection: Any
    database: str
    connection_options: dict[str, Any] = field(repr=False)
    vgroups: int = 4
    buffer_mb: int = 256


@pytest.fixture(scope="module", autouse=True)
def isolated_probe() -> Iterator[None]:
    if os.environ.get("WIND_HUB_QUALIFICATION") == "1":
        from tests.support.qualification_storage import wide_instance

        with wide_instance():
            yield
    else:
        yield


@pytest.fixture
def wide_probe(request: pytest.FixtureRequest) -> Iterator[Probe]:
    """Require explicit opt-in and the exact server and driver versions."""
    if os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_PROBE") != "1":
        pytest.skip("enable isolated D2 probe explicitly")
    endpoint = os.environ.get("WIND_HUB_TEST_TDENGINE_ENDPOINT")
    password = os.environ.get("WIND_HUB_TEST_TDENGINE_PASSWORD")
    if not endpoint or password is None:
        pytest.fail("D2 requires a dedicated endpoint and credential")
    host, separator, port = endpoint.rpartition(":")
    if not separator or not host or not port.isdecimal():
        pytest.fail("expected TDengine host:port")
    driver = pytest.importorskip("taosws")
    assert version("taos-ws-py") == "0.7.1"
    options = {
        "user": os.environ.get("WIND_HUB_TDENGINE_USER", "root"),
        "password": password,
        "host": host,
        "port": int(port),
        "read_timeout": "10",
    }
    connection = driver.connect(**options)
    vgroups, buffer_mb = getattr(request, "param", (4, 256))
    assert vgroups in (2, 4, 8) and buffer_mb in (128, 256, 512)
    database = "whd2_" + uuid.uuid4().hex
    created = False
    try:
        assert list(connection.query("SELECT SERVER_VERSION()"))[0][0] == "3.3.6.13"
        connection.execute(
            f"CREATE DATABASE {database} PRECISION 'us' DURATION 30d KEEP 1095d "
            f"VGROUPS {vgroups} BUFFER {buffer_mb} REPLICA 1 COMP 2 CACHEMODEL 'none' "
            "WAL_LEVEL 2 WAL_FSYNC_PERIOD 0"
        )
        created = True
        yield Probe(driver, connection, database, options, vgroups, buffer_mb)
    finally:
        try:
            if created:
                cleanup = driver.connect(**options)
                try:
                    cleanup.execute(f"DROP DATABASE {database}")
                finally:
                    cleanup.close()
        finally:
            connection.close()


def _create_family(probe: Probe, level: str, kind: str, devices: int = 2) -> None:
    """Create a versioned 500-column family and distinct device subtables."""
    columns = ", ".join(f"p{i:03d}_v1_0_0 {kind}" for i in range(_POINT_COUNT))
    db = probe.database
    probe.connection.execute(
        f"CREATE STABLE {db}.{level}_v1_0_0 "
        f"(ts TIMESTAMP, {columns}, quality VARBINARY(125)) TAGS (device_id VARCHAR(64))"
    )
    for index in range(devices):
        probe.connection.execute(
            f"CREATE TABLE {db}.{level}_d{index} "
            f"USING {db}.{level}_v1_0_0 TAGS ('wtg_{index:03d}')"
        )


def _bind(
    probe: Probe,
    *,
    table: str | None,
    timestamps: list[int],
    base: int,
    missing_first: bool = False,
    tag: str | None = None,
) -> Any:
    """Build distinct changing values and the corresponding quality column."""
    driver = probe.driver
    columns = [driver.micros_timestamps_to_column(timestamps)]
    for point in range(_POINT_COUNT):
        values = [
            None if missing_first and point == 0 else base + point + index
            for index in range(len(timestamps))
        ]
        columns.append(driver.big_ints_to_column(values))
    quality = bytes([0x54]) + _QUALITY[1:] if missing_first else _QUALITY
    columns.append(driver.varbinary_to_column([quality] * len(timestamps)))
    tags = [driver.varchar_to_tag(tag)] if tag is not None else None
    return driver.stmt2_bind_param_view(table_name=table, tags=tags, columns=columns)


def _single_statement(probe: Probe, table: str) -> Any:
    """Prepare a complete-row statement for one precreated table."""
    statement = probe.connection.stmt2_statement()
    try:
        placeholders = ", ".join(["?"] * (_POINT_COUNT + 2))
        statement.prepare(f"INSERT INTO {probe.database}.{table} VALUES ({placeholders})")
    except BaseException:
        statement.close()
        raise
    return statement


def _assert_row(
    probe: Probe,
    table: str,
    timestamp: int,
    base: int,
    *,
    missing_first: bool = False,
) -> None:
    """Check every physical point and quality byte independently."""
    rows = list(
        probe.connection.query(f"SELECT * FROM {probe.database}.{table} WHERE ts = {timestamp}")
    )
    assert len(rows) == 1
    row = rows[0]
    assert len(row) == _POINT_COUNT + 2
    expected = [base + i for i in range(_POINT_COUNT)]
    if missing_first:
        expected[0] = None
    assert list(row[1:-1]) == expected
    quality = bytes([0x54]) + _QUALITY[1:] if missing_first else _QUALITY
    assert bytes(row[-1]) == quality


def test_td08_full_row_and_null_overwrite(wide_probe: Probe) -> None:
    """A later complete row must replace all previous values including NULL."""
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT")
    ts = time.time_ns() // 1000
    for base, missing in [(100, False), (100, False), (200, True)]:
        statement = _single_statement(probe, "protocol_d0")
        try:
            statement.bind(
                [_bind(probe, table=None, timestamps=[ts], base=base, missing_first=missing)]
            )
            assert statement.execute() >= 0
        finally:
            statement.close()
    # 终态独立回读：后写完整行覆盖先前值（含 NULL 真实覆盖），同 ts 不产生重复行。
    _assert_row(probe, "protocol_d0", ts, 200, missing_first=True)


def test_td02_td03_multitable_and_statement_reuse(wide_probe: Probe) -> None:
    """Probe the documented STMT2 dynamic-subtable form and statement reuse."""
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT")
    ts = time.time_ns() // 1000
    placeholders = ", ".join(["?"] * (_POINT_COUNT + 2))
    probe.connection.execute(f"USE {probe.database}")
    statement = probe.connection.stmt2_statement()
    try:
        statement.prepare(
            f"INSERT INTO ? USING {probe.database}.protocol_v1_0_0 "
            f"TAGS (?) VALUES ({placeholders})"
        )
        for cycle in range(2):
            moment = ts + cycle * 100_000
            statement.bind(
                [
                    _bind(
                        probe,
                        table=f"protocol_d{device}",
                        tag=f"wtg_{device:03d}",
                        timestamps=[moment],
                        base=cycle * 1000 + device * 10000,
                    )
                    for device in range(2)
                ]
            )
            assert statement.execute() >= 0
            for device in range(2):
                _assert_row(
                    probe,
                    f"protocol_d{device}",
                    moment,
                    cycle * 1000 + device * 10000,
                )
    finally:
        statement.close()


@pytest.mark.parametrize(
    ("level", "kind"),
    [("raw", "VARBINARY(8)"), ("protocol", "FLOAT"), ("business", "DOUBLE")],
)
def test_td11_wide_schema_and_quality(wide_probe: Probe, level: str, kind: str) -> None:
    """Create and inspect 500 distinct columns in each data level."""
    probe = wide_probe
    _create_family(probe, level, kind)
    table = f"{probe.database}.{level}_d0"
    described = list(probe.connection.query(f"DESCRIBE {table}"))
    assert len(described) == _POINT_COUNT + 3
    assert str(described[0][0]).lower() == "ts"
    for index, row in enumerate(described[1 : _POINT_COUNT + 1]):
        assert str(row[0]).lower() == f"p{index:03d}_v1_0_0"
        assert str(row[1]).upper() == kind.split("(")[0]
        if level == "raw":
            assert int(row[2]) == 8
    quality = described[_POINT_COUNT + 1]
    assert str(quality[0]).lower() == "quality"
    assert str(quality[1]).upper() == "VARBINARY"
    assert int(quality[2]) == 125
    driver = probe.driver
    ts = time.time_ns() // 1000
    raw_values = [bytes([0, 255, index % 256, index // 256]) for index in range(_POINT_COUNT)]
    numeric_values = [index + 0.25 for index in range(_POINT_COUNT)]
    if level == "raw":
        columns = [driver.varbinary_to_column([value]) for value in raw_values]
        expected: list[bytes] | list[float] = raw_values
    elif level == "protocol":
        columns = [driver.floats_to_column([value]) for value in numeric_values]
        expected = numeric_values
    else:
        columns = [driver.doubles_to_column([value]) for value in numeric_values]
        expected = numeric_values
    statement = _single_statement(probe, f"{level}_d0")
    try:
        binding = driver.stmt2_bind_param_view(
            table_name=None,
            tags=None,
            columns=[
                driver.micros_timestamps_to_column([ts]),
                *columns,
                driver.varbinary_to_column([_QUALITY]),
            ],
        )
        statement.bind([binding])
        assert statement.execute() >= 0
    finally:
        statement.close()
    rows = list(probe.connection.query(f"SELECT * FROM {table} WHERE ts = {ts}"))
    assert len(rows) == 1
    assert list(rows[0][1:-1]) == expected
    assert bytes(rows[0][-1]) == _QUALITY


def test_td12_database_parameters(wide_probe: Probe) -> None:
    """Verify actual server DDL, not merely successful CREATE DATABASE."""
    ddl = str(
        list(wide_probe.connection.query(f"SHOW CREATE DATABASE {wide_probe.database}"))[0][-1]
    ).upper()
    normalized = " ".join(ddl.split())
    for fragment in (
        "PRECISION 'US'",
        "VGROUPS 4",
        "BUFFER 256",
        "REPLICA 1",
        "COMP 2",
        "CACHEMODEL 'NONE'",
        "WAL_LEVEL 2",
        "WAL_FSYNC_PERIOD 0",
    ):
        assert fragment in normalized, ddl
    assert "DURATION 30D" in normalized or "DURATION 43200M" in normalized, ddl
    assert "KEEP 1095D" in normalized or "KEEP 1576800M" in normalized, ddl


def _run_writer(
    probe: Probe,
    devices: list[int],
    *,
    start_us: int,
    cycles: int,
    batch_cycles: int,
) -> list[float]:
    """Write one bounded device stripe with an independent connection."""
    connection = probe.driver.connect(**probe.connection_options)
    local = Probe(probe.driver, connection, probe.database, probe.connection_options)
    timings: list[float] = []
    statement = None
    try:
        connection.execute(f"USE {probe.database}")
        statement = connection.stmt2_statement()
        placeholders = ", ".join(["?"] * (_POINT_COUNT + 2))
        statement.prepare(
            f"INSERT INTO ? USING {probe.database}.protocol_v1_0_0 "
            f"TAGS (?) VALUES ({placeholders})"
        )
        for first in range(0, cycles, batch_cycles):
            end = min(first + batch_cycles, cycles)
            timestamps = [start_us + i * 100_000 for i in range(first, end)]
            started = time.perf_counter()
            statement.bind(
                [
                    _bind(
                        local,
                        table=f"protocol_d{device}",
                        tag=f"wtg_{device:03d}",
                        timestamps=timestamps,
                        base=device * 1_000_000 + first,
                    )
                    for device in devices
                ]
            )
            assert statement.execute() >= 0
            timings.append(time.perf_counter() - started)
    finally:
        try:
            if statement is not None:
                statement.close()
        finally:
            connection.close()
    return timings


def _verify_workload(probe: Probe, devices: int, cycles: int, start_us: int) -> None:
    """Check every physical value and quality byte after timed ingestion."""
    for device in range(devices):
        rows = probe.connection.query(
            "SELECT CAST(ts AS BIGINT), "
            + ", ".join(f"p{i:03d}_v1_0_0" for i in range(_POINT_COUNT))
            + f", quality FROM {probe.database}.protocol_d{device} ORDER BY ts"
        )
        count = 0
        for index, row in enumerate(rows):
            assert int(row[0]) == start_us + index * 100_000
            expected = [device * 1_000_000 + index + point for point in range(_POINT_COUNT)]
            assert list(row[1:-1]) == expected
            assert bytes(row[-1]) == _QUALITY
            count += 1
        assert count == cycles


def _read_while_writing(probe: Probe, stop: Event, ready: Event) -> int:
    """Run independent historical queries until the writer completes."""
    connection = probe.driver.connect(**probe.connection_options)
    count = 0
    try:
        ready.set()
        while not stop.is_set():
            list(connection.query(f"SELECT COUNT(*) FROM {probe.database}.protocol_v1_0_0"))
            count += 1
            stop.wait(0.1)
    finally:
        connection.close()
    return count


def _run_single_table_writer(
    probe: Probe,
    devices: list[int],
    *,
    start_us: int,
    cycles: int,
    batch_cycles: int,
) -> list[float]:
    """Measure the supported per-table statement path without claiming multi-table reuse."""
    connection = probe.driver.connect(**probe.connection_options)
    local = Probe(probe.driver, connection, probe.database, probe.connection_options)
    timings: list[float] = []
    try:
        for device in devices:
            for first in range(0, cycles, batch_cycles):
                end = min(first + batch_cycles, cycles)
                statement = _single_statement(local, f"protocol_d{device}")
                try:
                    started = time.perf_counter()
                    statement.bind(
                        [
                            _bind(
                                local,
                                table=None,
                                timestamps=[start_us + i * 100_000 for i in range(first, end)],
                                base=device * 1_000_000 + first,
                            )
                        ]
                    )
                    assert statement.execute() >= 0
                    timings.append(time.perf_counter() - started)
                finally:
                    statement.close()
    finally:
        connection.close()
    return timings


@pytest.mark.performance
@pytest.mark.slow
def test_td01_single_table_native_baseline(wide_probe: Probe, record_property: Any) -> None:
    """Measure real per-table STMT2 writes; this is not the multi-table TD02 target."""
    if os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY") != "1":
        pytest.skip("enable D2 capacity matrix explicitly")
    probe = wide_probe
    devices = int(os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_DEVICES", "30"))
    assert devices in (30, 100, 300)
    workers = 4
    cycles = int(os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_CYCLES", "600"))
    batch_cycles = 10
    assert 600 <= cycles <= 36_000
    _create_family(probe, "protocol", "BIGINT", devices=devices)
    start_us = time.time_ns() // 1000 - cycles * 100_000
    stripes = [list(range(worker, devices, workers)) for worker in range(workers)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        started = time.perf_counter()
        futures = [
            pool.submit(
                _run_single_table_writer,
                probe,
                stripe,
                start_us=start_us,
                cycles=cycles,
                batch_cycles=batch_cycles,
            )
            for stripe in stripes
        ]
        timings = [duration for future in futures for duration in future.result()]
        elapsed = time.perf_counter() - started
    _verify_workload(probe, devices, cycles, start_us)
    rows = devices * cycles
    ordered = sorted(timings)
    record_property("rows", rows)
    record_property("elapsed_seconds", elapsed)
    record_property("rows_per_second", rows / elapsed)
    record_property("points_per_second", rows * _POINT_COUNT / elapsed)
    record_property("payload_mb_per_second", rows * (_POINT_COUNT * 8 + 125) / elapsed / 1e6)
    record_property("batch_seconds_p95", ordered[int((len(ordered) - 1) * 0.95)])
    record_property("batch_seconds_p99", ordered[int((len(ordered) - 1) * 0.99)])
    record_property("statement_path", "per-table prepare/bind/execute/close; not multi-table")


@pytest.mark.performance
@pytest.mark.slow
@pytest.mark.parametrize(
    "wide_probe",
    [(2, 256), (4, 256), (8, 256), (4, 128), (4, 512)],
    indirect=True,
)
@pytest.mark.parametrize(("batch_cycles", "workers"), [(1, 1), (10, 1), (10, 2), (10, 4)])
@pytest.mark.parametrize("concurrent_read", [False, True])
def test_td01_td04_td05_td06_td10_capacity_matrix(
    wide_probe: Probe,
    batch_cycles: int,
    workers: int,
    concurrent_read: bool,
    record_property: Any,
) -> None:
    """Measure native ingestion alone and with independent query contention."""
    if os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY") != "1":
        pytest.skip("enable D2 capacity matrix explicitly")
    probe = wide_probe
    devices = int(os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_DEVICES", "30"))
    assert devices in (30, 100, 300)
    cycles = int(os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_CYCLES", "600"))
    assert 600 <= cycles <= 36_000
    _create_family(probe, "protocol", "BIGINT", devices=devices)
    start_us = time.time_ns() // 1000 - cycles * 100_000
    stop = Event()
    ready = Event()
    stripes = [list(range(worker, devices, workers)) for worker in range(workers)]
    with ThreadPoolExecutor(max_workers=workers + 1) as pool:
        reader = pool.submit(_read_while_writing, probe, stop, ready) if concurrent_read else None
        try:
            if reader is not None:
                assert ready.wait(timeout=10)
            started = time.perf_counter()
            futures = [
                pool.submit(
                    _run_writer,
                    probe,
                    stripe,
                    start_us=start_us,
                    cycles=cycles,
                    batch_cycles=batch_cycles,
                )
                for stripe in stripes
            ]
            timings = [duration for future in futures for duration in future.result()]
            elapsed = time.perf_counter() - started
        finally:
            stop.set()
        reads = reader.result() if reader is not None else 0
    _verify_workload(probe, devices, cycles, start_us)
    rows = devices * cycles
    record_property("vgroups", probe.vgroups)
    record_property("buffer_mb", probe.buffer_mb)
    record_property("rows", rows)
    record_property("elapsed_seconds", elapsed)
    record_property("rows_per_second", rows / elapsed)
    record_property("points_per_second", rows * _POINT_COUNT / elapsed)
    record_property("batch_seconds_median", statistics.median(timings))
    record_property("batch_seconds_max", max(timings))
    record_property("concurrent_queries", reads)
    if concurrent_read:
        assert reads > 0
    if probe.vgroups == 4 and probe.buffer_mb == 256 and workers == 4 and not concurrent_read:
        assert rows / elapsed >= 300


@pytest.mark.fault_injection
@pytest.mark.restart
def test_td07_acknowledged_rows_survive_container_restart(wide_probe: Probe) -> None:
    """Check acknowledged WAL persistence on an explicitly dedicated container."""
    if os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_RESTART") != "1":
        pytest.skip("enable dedicated destructive restart experiment explicitly")
    container = os.environ.get("WIND_HUB_TEST_TDENGINE_CONTAINER")
    if not container:
        pytest.fail("dedicated TDengine container name is required")
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT")
    ts = time.time_ns() // 1000
    statement = _single_statement(probe, "protocol_d0")
    try:
        statement.bind([_bind(probe, table=None, timestamps=[ts], base=123)])
        assert statement.execute() >= 0
    finally:
        statement.close()
    _restart_dedicated_container(probe, container)
    deadline = time.monotonic() + 120
    while True:
        try:
            connection = probe.driver.connect(**probe.connection_options)
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)
        else:
            break
    try:
        recovered = Probe(probe.driver, connection, probe.database, probe.connection_options)
        _assert_row(recovered, "protocol_d0", ts, 123)
    finally:
        connection.close()


def test_td11_reject_excessive_declared_row_width(wide_probe: Probe) -> None:
    """Reject an excessive RAW row declaration instead of silently truncating."""
    probe = wide_probe
    columns = ", ".join(f"p{i:03d} VARBINARY(2048)" for i in range(_POINT_COUNT))
    with pytest.raises(Exception) as error:
        probe.connection.execute(
            f"CREATE STABLE {probe.database}.oversized "
            f"(ts TIMESTAMP, {columns}, quality VARBINARY(125)) TAGS (device_id INT)"
        )
    message = str(error.value).lower()
    assert any(token in message for token in ("row", "length", "size", "column")), message


def _restart_dedicated_container(probe: Probe, container: str) -> None:
    """Require an explicitly labelled disposable container and a matching endpoint."""
    import json

    inspected = subprocess.run(
        ["docker", "inspect", container],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    details = json.loads(inspected.stdout)[0]
    labels = details["Config"].get("Labels") or {}
    assert labels.get("windhub.d2.disposable") == "true", "refuse non-test container"
    ports = details["NetworkSettings"]["Ports"].get("6041/tcp") or []
    assert probe.connection_options["host"] in {"127.0.0.1", "localhost"}
    assert any(int(port["HostPort"]) == probe.connection_options["port"] for port in ports)
    try:
        subprocess.run(["docker", "kill", container], check=True, timeout=30)
    finally:
        subprocess.run(["docker", "start", container], check=True, timeout=30)


def test_td07_partial_success_and_ordered_replay(wide_probe: Probe) -> None:
    """Observe partial native success and prove complete ordered replay restores values."""
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT")
    probe.connection.execute(
        f"CREATE STABLE {probe.database}.incompatible "
        "(ts TIMESTAMP, payload INT) TAGS (device_id VARCHAR(64))"
    )
    probe.connection.execute(
        f"CREATE TABLE {probe.database}.incompatible_d2 "
        f"USING {probe.database}.incompatible TAGS ('wtg_002')"
    )
    ts = time.time_ns() // 1000
    probe.connection.execute(f"USE {probe.database}")
    statement = probe.connection.stmt2_statement()
    placeholders = ", ".join(["?"] * (_POINT_COUNT + 2))
    try:
        statement.prepare(
            f"INSERT INTO ? USING {probe.database}.protocol_v1_0_0 "
            f"TAGS (?) VALUES ({placeholders})"
        )
        with pytest.raises(probe.driver.QueryError):
            statement.bind(
                [
                    _bind(probe, table="protocol_d0", tag="wtg_000", timestamps=[ts], base=10),
                    _bind(probe, table="incompatible_d2", tag="wtg_002", timestamps=[ts], base=20),
                ]
            )
            statement.execute()
    finally:
        statement.close()

    # Native multi-table failure may have applied zero or some rows.
    rows = list(
        probe.connection.query(f"SELECT COUNT(*) FROM {probe.database}.protocol_d0 WHERE ts = {ts}")
    )
    assert int(rows[0][0]) in (0, 1)
    for device, base in [(0, 10), (1, 20), (0, 30)]:
        statement = _single_statement(probe, f"protocol_d{device}")
        try:
            statement.bind([_bind(probe, table=None, timestamps=[ts], base=base)])
            assert statement.execute() >= 0
        finally:
            statement.close()
    _assert_row(probe, "protocol_d0", ts, 30)
    _assert_row(probe, "protocol_d1", ts, 20)


@pytest.mark.parametrize(
    ("kind", "binder", "values"),
    [
        ("BOOL", "bools_to_column", [False, True, None]),
        ("TINYINT", "tiny_ints_to_column", [-128, 127, None]),
        ("TINYINT UNSIGNED", "unsigned_tiny_ints_to_column", [0, 255, None]),
        ("SMALLINT", "small_ints_to_column", [-32768, 32767, None]),
        ("SMALLINT UNSIGNED", "unsigned_small_ints_to_column", [0, 65535, None]),
        ("INT", "ints_to_column", [-(2**31), 2**31 - 1, None]),
        ("INT UNSIGNED", "unsigned_ints_to_column", [0, 2**32 - 1, None]),
        ("BIGINT", "big_ints_to_column", [-(2**63), 2**63 - 1, None]),
        ("BIGINT UNSIGNED", "unsigned_big_ints_to_column", [0, 2**64 - 1, None]),
        ("FLOAT", "floats_to_column", [-1.25, 1.25, None]),
        ("DOUBLE", "doubles_to_column", [-1.25e100, 1.25e100, None]),
        ("VARCHAR(32)", "varchar_to_column", ["", "风机", None]),
        ("VARBINARY(8)", "varbinary_to_column", [b"\\x00", b"\\x00\\xff", None]),
    ],
)
def test_td11_native_type_boundaries(
    wide_probe: Probe, kind: str, binder: str, values: list[Any]
) -> None:
    """Probe each mapping without substituting SQL string literals for binding."""
    probe = wide_probe
    table = f"{probe.database}.type_probe"
    probe.connection.execute(f"CREATE TABLE {table} (ts TIMESTAMP, v {kind})")
    ts = time.time_ns() // 1000
    statement = probe.connection.stmt2_statement()
    try:
        statement.prepare(f"INSERT INTO {table} VALUES (?, ?)")
        column = getattr(probe.driver, binder)(values)
        binding = probe.driver.stmt2_bind_param_view(
            table_name=None,
            tags=None,
            columns=[
                probe.driver.micros_timestamps_to_column([ts, ts + 1, ts + 2]),
                column,
            ],
        )
        statement.bind([binding])
        assert statement.execute() >= 0
    finally:
        statement.close()
    rows = list(probe.connection.query(f"SELECT v FROM {table} ORDER BY ts"))
    actual = [row[0] for row in rows]
    assert actual == values


@pytest.mark.parametrize("wide_probe", [(2, 256), (4, 128), (4, 512), (8, 256)], indirect=True)
def test_td12_candidate_parameter_readback(wide_probe: Probe) -> None:
    """Verify alternative vgroup and buffer settings on the actual server."""
    probe = wide_probe
    ddl = " ".join(
        str(list(probe.connection.query(f"SHOW CREATE DATABASE {probe.database}"))[0][-1])
        .upper()
        .split()
    )
    assert f"VGROUPS {probe.vgroups}" in ddl
    assert f"BUFFER {probe.buffer_mb}" in ddl
    assert "WAL_LEVEL 2" in ddl
    assert "WAL_FSYNC_PERIOD 0" in ddl


@pytest.mark.performance
@pytest.mark.slow
def test_td09_compression_measurement(wide_probe: Probe, record_property: Any) -> None:
    """Write deterministic changing data and record native compressed storage size.

    Native disk-usage metadata is a capability probe, not an assumed ratio.
    """
    if os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY") != "1":
        pytest.skip("enable D2 capacity and compression experiments explicitly")
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT", devices=1)
    cycles = 6000
    start_us = time.time_ns() // 1000 - cycles * 100_000
    rng = random.Random(20261125)
    statement = _single_statement(probe, "protocol_d0")
    expected_rows: list[list[int]] = []
    try:
        for first in range(0, cycles, 100):
            timestamps = [start_us + i * 100_000 for i in range(first, first + 100)]
            rows = [
                [point * 1000 + index + rng.randrange(-50, 51) for point in range(_POINT_COUNT)]
                for index in range(first, first + 100)
            ]
            expected_rows.extend(rows)
            columns = [probe.driver.micros_timestamps_to_column(timestamps)]
            columns.extend(
                probe.driver.big_ints_to_column([row[point] for row in rows])
                for point in range(_POINT_COUNT)
            )
            columns.append(probe.driver.varbinary_to_column([_QUALITY] * len(rows)))
            statement.bind(
                [probe.driver.stmt2_bind_param_view(table_name=None, tags=None, columns=columns)]
            )
            assert statement.execute() >= 0
    finally:
        statement.close()
    probe.connection.execute(f"FLUSH DATABASE {probe.database}")
    rows = probe.connection.query(f"SELECT * FROM {probe.database}.protocol_d0 ORDER BY ts")
    count = 0
    for index, row in enumerate(rows):
        assert list(row[1:-1]) == expected_rows[index]
        assert bytes(row[-1]) == _QUALITY
        count += 1
    assert count == cycles
    record_property("uncompressed_payload_bytes", cycles * (8 + _POINT_COUNT * 8 + 125))
    # Preserve raw server metadata so an independent reviewer can distinguish
    # compressed data, WAL, indexes and metadata rather than inventing a ratio.
    usage = list(probe.connection.query(f"SHOW {probe.database}.VGROUPS"))
    assert usage, "native storage statistics are required for TD09"
    record_property("native_storage_statistics", repr(usage))


_STAGE_CYCLES = 600
_STAGE_BATCH_CYCLES = 10
_STAGE_NAMES = ("build", "prepare", "bind", "execute")


def _run_stmt2_stage_writer(
    probe: Probe,
    devices: list[int],
    *,
    start_us: int,
) -> dict[str, list[float]]:
    """Reuse one dynamic-subtable statement and time native stages separately."""
    connection = probe.driver.connect(**probe.connection_options)
    local = Probe(probe.driver, connection, probe.database, probe.connection_options)
    timings = {name: [] for name in _STAGE_NAMES}
    statement = None
    try:
        connection.execute(f"USE {probe.database}")
        statement = connection.stmt2_statement()
        placeholders = ", ".join(["?"] * (_POINT_COUNT + 2))
        started = time.perf_counter()
        statement.prepare(
            f"INSERT INTO ? USING {probe.database}.protocol_v1_0_0 "
            f"TAGS (?) VALUES ({placeholders})"
        )
        timings["prepare"].append(time.perf_counter() - started)
        for first in range(0, _STAGE_CYCLES, _STAGE_BATCH_CYCLES):
            end = min(first + _STAGE_BATCH_CYCLES, _STAGE_CYCLES)
            timestamps = [start_us + index * 100_000 for index in range(first, end)]
            started = time.perf_counter()
            bindings = [
                _bind(
                    local,
                    table=f"protocol_d{device}",
                    tag=f"wtg_{device:03d}",
                    timestamps=timestamps,
                    base=device * 1_000_000 + first,
                )
                for device in devices
            ]
            timings["build"].append(time.perf_counter() - started)
            started = time.perf_counter()
            statement.bind(bindings)
            timings["bind"].append(time.perf_counter() - started)
            started = time.perf_counter()
            assert statement.execute() >= 0
            timings["execute"].append(time.perf_counter() - started)
    finally:
        try:
            if statement is not None:
                statement.close()
        finally:
            connection.close()
    return timings


def _read_client_rss_mb() -> float:
    with open("/proc/self/statm", encoding="ascii") as statm:
        resident_pages = int(statm.read().split()[1])
    return resident_pages * os.sysconf("SC_PAGE_SIZE") / 1e6


def _sample_client_rss(stop: Event, samples: list[float]) -> None:
    while not stop.is_set():
        samples.append(_read_client_rss_mb())
        stop.wait(0.05)


def _latency_ms(values: list[float]) -> dict[str, float]:
    """Use nearest-rank percentiles, including the single-prepare worker case."""
    ordered = sorted(value * 1000 for value in values)
    assert ordered
    return {
        f"p{percentile}": ordered[
            min(len(ordered) - 1, max(0, int(len(ordered) * percentile / 100 + 0.999999) - 1))
        ]
        for percentile in (50, 95, 99)
    }


def _record_stage_evidence(record_property: Any, name: str, evidence: dict[str, Any]) -> None:
    payload = json.dumps(evidence, ensure_ascii=False, sort_keys=True)
    record_property(name, payload)
    print(f"{name}={payload}")


def _verify_stage_readback(probe: Probe, devices: int, start_us: int) -> None:
    """Read every cycle and fully validate 500 points on one row per device."""
    sentinel_points = (0, 1, 249, 498, 499)
    selected_columns = ", ".join(f"p{point:03d}_v1_0_0" for point in sentinel_points)
    for device in range(devices):
        rows = probe.connection.query(
            f"SELECT CAST(ts AS BIGINT), {selected_columns}, quality "
            f"FROM {probe.database}.protocol_d{device} ORDER BY ts"
        )
        count = 0
        for cycle, row in enumerate(rows):
            assert int(row[0]) == start_us + cycle * 100_000
            expected = [device * 1_000_000 + cycle + point for point in sentinel_points]
            assert list(row[1:-1]) == expected
            assert bytes(row[-1]) == _QUALITY
            count += 1
        assert count == _STAGE_CYCLES
        middle = _STAGE_CYCLES // 2
        _assert_row(
            probe,
            f"protocol_d{device}",
            start_us + middle * 100_000,
            device * 1_000_000 + middle,
        )


@pytest.mark.performance
@pytest.mark.slow
@pytest.mark.parametrize("devices", [30, 100, 300])
@pytest.mark.parametrize("workers", [1, 2, 4])
def test_td13_stmt2_dynamic_subtable_stage_matrix(
    wide_probe: Probe,
    devices: int,
    workers: int,
    record_property: Any,
) -> None:
    """Measure dynamic-subtable STMT2 independently of the legacy capacity matrix."""
    if os.environ.get("WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY") != "1":
        pytest.skip("enable D2 capacity matrix explicitly")
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT", devices=0)
    start_us = time.time_ns() // 1000 - _STAGE_CYCLES * 100_000
    stripes = [list(range(worker, devices, workers)) for worker in range(workers)]
    stop = Event()
    rss_samples = [_read_client_rss_mb()]
    sampler = Thread(target=_sample_client_rss, args=(stop, rss_samples), daemon=True)
    cpu_start = os.times()
    sampler.start()
    try:
        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                pool.submit(_run_stmt2_stage_writer, probe, stripe, start_us=start_us)
                for stripe in stripes
            ]
            results = [future.result() for future in futures]
        elapsed = time.perf_counter() - started
    finally:
        stop.set()
        sampler.join(timeout=5)
    cpu_end = os.times()
    rss_samples.append(_read_client_rss_mb())
    assert not sampler.is_alive()
    rows = devices * _STAGE_CYCLES
    payload_bytes = rows * (8 + _POINT_COUNT * 8 + len(_QUALITY))
    client_cpu_seconds = (cpu_end.user + cpu_end.system) - (cpu_start.user + cpu_start.system)
    timings = {
        name: [duration for result in results for duration in result[name]] for name in _STAGE_NAMES
    }
    evidence = {
        "api": "INSERT INTO ? USING db.stable TAGS (?) VALUES (...)",
        "batch_cycles": _STAGE_BATCH_CYCLES,
        "client_cpu_one_core_percent": client_cpu_seconds / elapsed * 100,
        "client_cpu_seconds": client_cpu_seconds,
        "client_rss_peak_mb": max(rss_samples),
        "cycles_per_device": _STAGE_CYCLES,
        "devices": devices,
        "driver_version": version("taos-ws-py"),
        "elapsed_seconds": elapsed,
        "latency_ms": {name: _latency_ms(timings[name]) for name in _STAGE_NAMES},
        "mb_per_second": payload_bytes / elapsed / 1e6,
        "mixed_subtables_per_statement": True,
        "payload_bytes": payload_bytes,
        "points_per_second": rows * _POINT_COUNT / elapsed,
        "readback": "every device/all 600 cycles: ts, five sentinel points, quality; "
        "one middle row per device: all 500 points and quality",
        "rows": rows,
        "rows_per_second": rows / elapsed,
        "server_version": "3.3.6.13",
        "statement_reuse": "one prepare per worker; 60 bind/execute batches",
        "subtables_precreated": False,
        "timing_boundary": "wall: worker connection/USE/prepare, column-view construction, "
        "native bind/execute and executor join; excludes close and all readback; "
        "prepare/bind/execute timings wrap only the named native call",
        "workers": workers,
    }
    _verify_stage_readback(probe, devices, start_us)
    evidence["readback_verified"] = True
    _record_stage_evidence(record_property, "stmt2_stage_metrics", evidence)


@pytest.mark.performance
def test_td13_plain_multitable_sql_control(wide_probe: Probe, record_property: Any) -> None:
    """Use ordinary multi-table SQL as a small independent STMT2 control."""
    probe = wide_probe
    devices = 3
    cycles = 4
    _create_family(probe, "protocol", "BIGINT", devices=0)
    start_us = time.time_ns() // 1000 - cycles * 100_000
    started = time.perf_counter()
    table_clauses = []
    for device in range(devices):
        values = []
        for cycle in range(cycles):
            row = [str(start_us + cycle * 100_000)]
            row.extend(str(device * 1_000_000 + cycle + point) for point in range(_POINT_COUNT))
            row.append(f"'\\x{_QUALITY.hex()}'")
            values.append("(" + ", ".join(row) + ")")
        table_clauses.append(
            f"{probe.database}.protocol_d{device} USING {probe.database}.protocol_v1_0_0 "
            f"TAGS ('wtg_{device:03d}') VALUES " + ", ".join(values)
        )
    sql = "INSERT INTO " + " ".join(table_clauses)
    build_seconds = time.perf_counter() - started
    started = time.perf_counter()
    assert probe.connection.execute(sql) >= 0
    execute_seconds = time.perf_counter() - started
    elapsed = build_seconds + execute_seconds
    for device in range(devices):
        for cycle in range(cycles):
            _assert_row(
                probe,
                f"protocol_d{device}",
                start_us + cycle * 100_000,
                device * 1_000_000 + cycle,
            )
    rows = devices * cycles
    payload_bytes = rows * (8 + _POINT_COUNT * 8 + len(_QUALITY))
    _record_stage_evidence(
        record_property,
        "plain_sql_control_metrics",
        {
            "api": "ordinary multi-table SQL INSERT with USING/TAGS; no STMT2",
            "build_seconds": build_seconds,
            "cycles_per_device": cycles,
            "devices": devices,
            "elapsed_seconds": elapsed,
            "execute_seconds": execute_seconds,
            "mb_per_second": payload_bytes / elapsed / 1e6,
            "payload_bytes": payload_bytes,
            "points_per_second": rows * _POINT_COUNT / elapsed,
            "readback_verified": "all rows/all 500 points and quality",
            "rows": rows,
            "rows_per_second": rows / elapsed,
            "sql_bytes": len(sql.encode()),
            "timing_boundary": "SQL literal construction plus one native execute; "
            "excludes readback",
        },
    )


def test_td13_stmt2_conflict_unknown_and_ordered_replay(
    wide_probe: Probe, record_property: Any
) -> None:
    """Treat a failed native request as UNKNOWN, then replay valid writes in order."""
    probe = wide_probe
    _create_family(probe, "protocol", "BIGINT", devices=0)
    probe.connection.execute(
        f"CREATE STABLE {probe.database}.incompatible "
        "(ts TIMESTAMP, payload INT) TAGS (device_id VARCHAR(64))"
    )
    probe.connection.execute(
        f"CREATE TABLE {probe.database}.incompatible_d2 "
        f"USING {probe.database}.incompatible TAGS ('wtg_002')"
    )
    ts = time.time_ns() // 1000
    placeholders = ", ".join(["?"] * (_POINT_COUNT + 2))
    sql = (
        f"INSERT INTO ? USING {probe.database}.protocol_v1_0_0 " f"TAGS (?) VALUES ({placeholders})"
    )
    probe.connection.execute(f"USE {probe.database}")
    statement = probe.connection.stmt2_statement()
    failed_stage = "bind"
    try:
        statement.prepare(sql)
        try:
            statement.bind(
                [
                    _bind(probe, table="protocol_d0", tag="wtg_000", timestamps=[ts], base=10),
                    _bind(
                        probe,
                        table="incompatible_d2",
                        tag="wtg_002",
                        timestamps=[ts],
                        base=20,
                    ),
                    _bind(probe, table="protocol_d1", tag="wtg_001", timestamps=[ts], base=30),
                ]
            )
            failed_stage = "execute"
            statement.execute()
        except probe.driver.Error as error:
            native_error = {
                "message": str(error),
                "stage": failed_stage,
                "type": type(error).__name__,
            }
        else:
            pytest.fail("conflicting subtable unexpectedly succeeded")
    finally:
        statement.close()
    observed = list(
        probe.connection.query(
            f"SELECT TBNAME, p000_v1_0_0 FROM {probe.database}.protocol_v1_0_0 WHERE ts = {ts}"
        )
    )
    assert len(observed) in (0, 1, 2)
    replay_order = [("protocol_d0", 110), ("protocol_d1", 120), ("protocol_d0", 130)]
    statement = probe.connection.stmt2_statement()
    try:
        statement.prepare(sql)
        for table, base in replay_order:
            device = int(table.rsplit("d", 1)[1])
            statement.bind(
                [
                    _bind(
                        probe,
                        table=table,
                        tag=f"wtg_{device:03d}",
                        timestamps=[ts],
                        base=base,
                    )
                ]
            )
            assert statement.execute() >= 0
    finally:
        statement.close()
    _assert_row(probe, "protocol_d0", ts, 130)
    _assert_row(probe, "protocol_d1", ts, 120)
    _record_stage_evidence(
        record_property,
        "stmt2_conflict_replay",
        {
            "client_result_after_native_error": "UNKNOWN",
            "native_error": native_error,
            "observed_rows_after_error": [list(row) for row in observed],
            "partial_success_observed": 0 < len(observed) < 3,
            "requested_subtables": 3,
            "replay_order": [list(item) for item in replay_order],
            "replay_verified": "protocol_d0=130, protocol_d1=120; all 500 points and quality",
            "valid_rows_in_failed_request": 2,
        },
    )


def test_td14_production_five_tag_multitable_stmt2(wide_probe: Probe) -> None:
    """Exercise the real Storage tag shape, not the one-tag capability surrogate."""
    probe = wide_probe
    database = probe.database
    columns = ", ".join(f"p{i:03d}_v1_0_0 BIGINT" for i in range(_POINT_COUNT))
    probe.connection.execute(
        f"CREATE STABLE {database}.production "
        f"(ts TIMESTAMP, {columns}, quality VARBINARY(125)) "
        "TAGS (device_id VARCHAR(128), device_type VARCHAR(64), "
        "point_table_id VARCHAR(192), data_level TINYINT, "
        "schema_fingerprint VARCHAR(64))"
    )
    probe.connection.execute(f"USE {database}")
    placeholders = ", ".join("?" for _ in range(_POINT_COUNT + 2))
    statement = probe.connection.stmt2_statement()
    try:
        statement.prepare(
            f"INSERT INTO ? USING {database}.production "
            f"TAGS (?, ?, ?, ?, ?) VALUES ({placeholders})"
        )
        start = time.time_ns() // 1000
        for cycle in range(2):
            bindings = []
            for device in range(2):
                timestamp = start + cycle * 100000
                values = [
                    probe.driver.micros_timestamps_to_column([timestamp]),
                    *(
                        probe.driver.big_ints_to_column([device * 1000 + cycle + point])
                        for point in range(_POINT_COUNT)
                    ),
                    probe.driver.varbinary_to_column([_QUALITY]),
                ]
                bindings.append(
                    probe.driver.stmt2_bind_param_view(
                        table_name=f"production_d{device}",
                        tags=[
                            probe.driver.varchar_to_tag(f"wtg_{device:03d}"),
                            probe.driver.varchar_to_tag("wind"),
                            probe.driver.varchar_to_tag("point_table"),
                            probe.driver.int_to_tag(2),
                            probe.driver.varchar_to_tag("a" * 64),
                        ],
                        columns=values,
                    )
                )
            statement.bind(bindings)
            assert statement.execute() >= 0
        for device in range(2):
            rows = list(
                probe.connection.query(f"SELECT * FROM {database}.production_d{device} ORDER BY ts")
            )
            assert len(rows) == 2
            for cycle, row in enumerate(rows):
                assert list(row[1:-1]) == [
                    device * 1000 + cycle + point for point in range(_POINT_COUNT)
                ]
                assert bytes(row[-1]) == _QUALITY
            tags = list(probe.connection.query(f"SHOW TAGS FROM {database}.production_d{device}"))
            assert len(tags) == 5
            assert str(tags[3][5]) == "2"
    finally:
        statement.close()
