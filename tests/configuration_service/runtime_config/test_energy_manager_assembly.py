"""EnergyManager typed DTO assembly and write-path validation over a migrated copy.

Reuses the shipped seed's real Farm/Device/PointTable identities on an isolated
Schema 2.1.0 copy; the shipped seed is never modified.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from configuration_service.energy_runtime import assemble_energy_manager
from configuration_service.mutations import ConfigurationWriter
from contracts import common_pb2 as common
from contracts import energy_manager_config_pb2 as config_pb
from contracts import energy_manager_pb2 as energy_pb

pytestmark = [pytest.mark.module, pytest.mark.functional]

SERVICE_ID = "energy-manager-test"
FARM_ID = "simulation"
DEVICE_ID = "WTG_SIM01"
MODEL_ID = "wtg_sim_physical"
BUSINESS_POINT = "blade_1_pitch_angle"


def _mode_options(
    mode: int = energy_pb.CONTROL_MODE_AGC,
    *,
    enabled: bool = True,
    cycle_s: float = 1.0,
    target_source: int = config_pb.ENERGY_TARGET_SOURCE_GRPC,
    control_law: int = config_pb.ENERGY_CONTROL_LAW_PI,
) -> bytes:
    return config_pb.EnergyControlModeOptions(
        mode=mode,
        channel=energy_pb.CONTROL_CHANNEL_P,
        enabled=enabled,
        target_source=target_source,
        control_law=control_law,
        cycle_s=cycle_s,
        input_validity_s=5.0,
        target_max_age_s=10.0,
        target_kind="p_agc_kw",
    ).SerializeToString(deterministic=True)


def _policy_options(
    direction: int,
    *,
    cycle_s: float = 2.0,
    triggers: tuple[int, ...] = (
        config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,
    ),
) -> bytes:
    policy = config_pb.EnergyAllocationPolicyOptions(
        control_mode=energy_pb.CONTROL_MODE_AGC,
        channel=energy_pb.CONTROL_CHANNEL_P,
        direction=direction,
        strategy=config_pb.ENERGY_ALLOCATION_EQUAL,
        cycle_s=cycle_s,
        tolerance=0.5,
        baseline_source="measured",
        equal_mode="equal_power",
    )
    policy.event_triggers.extend(triggers)
    return policy.SerializeToString()


def _capability() -> config_pb.EnergyDeviceCapabilityOptions:
    capability = config_pb.EnergyDeviceCapabilityOptions(
        kind=config_pb.ENERGY_CAPABILITY_GUARANTEED_RECTANGLE,
        policy=config_pb.ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE,
        p_min_kw=0.0,
        p_max_kw=2000.0,
        q_min_kvar=-500.0,
        q_max_kvar=500.0,
        filter_p_s=1.0,
        filter_q_s=1.0,
    )
    return capability


def _command_p() -> config_pb.EnergyCommandChannelOptions:
    return config_pb.EnergyCommandChannelOptions(
        semantic=config_pb.ENERGY_COMMAND_POWER_TRACKING,
        measurement_location=config_pb.ENERGY_MEASUREMENT_DEVICE_TERMINAL,
        measurement_scale=1.0,
        measurement_offset=0.0,
    )


def _device_options() -> bytes:
    return config_pb.EnergyDeviceBinding(
        device_id=DEVICE_ID,
        model_id=MODEL_ID,
        farm_id=FARM_ID,
        dispatch_policy_p="participate",
        dispatch_policy_q="read_only",
        capability=_capability(),
        command_p=_command_p(),
    ).SerializeToString(deterministic=True)


def _point_options() -> bytes:
    """Read-only measurement binding (business point mapping)."""
    return config_pb.EnergyPointBinding(
        device_id=DEVICE_ID,
        point_role="p_meas",
        business_point_id=BUSINESS_POINT,
        data_type="float32",
        unit="degree",
        scope="DEVICE",
        valid_for_s=5.0,
        channel=energy_pb.CONTROL_CHANNEL_P,
    ).SerializeToString(deterministic=True)


def _write_point_options() -> bytes:
    """Writable Commander mapping; command units are kW by contract."""
    return config_pb.EnergyPointBinding(
        device_id=DEVICE_ID,
        point_role="p_set",
        scope="DEVICE",
        unit="kW",
        channel=energy_pb.CONTROL_CHANNEL_P,
        commander_point_id="commander-point-p",
        expected_commander_revision="revision-1",
    ).SerializeToString(deterministic=True)


def _install_valid_service(db: sqlite3.Connection) -> None:
    db.execute(
        """INSERT INTO serv_energy_manager (
               id,name,configuration_id,farm_id,hostname,bind_host,port,enabled,
               redis_endpoint,commander_endpoint,t_config_rpc_s,t_send_s,t_rpc_s,
               t_query_s,t_state_s,batch_size,stream_buffer_size,max_subscriptions,
               startup_control_policy)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            SERVICE_ID,
            "em-test",
            "configuration",
            FARM_ID,
            "em-test",
            "127.0.0.1",
            50061,
            1,
            "redis:6379",
            "commander:50051",
            10.0,
            1.0,
            5.0,
            2.0,
            3.0,
            64,
            256,
            8,
            b"",
        ),
    )
    db.execute(
        "INSERT INTO serv_energy_manager_mode (service_id,control_mode,options) " "VALUES (?,?,?)",
        (SERVICE_ID, "AGC", _mode_options()),
    )
    for direction in ("UP", "DOWN"):
        enum = (
            config_pb.ENERGY_DIRECTION_UP if direction == "UP" else config_pb.ENERGY_DIRECTION_DOWN
        )
        db.execute(
            "INSERT INTO serv_energy_manager_policy "
            "(service_id,control_mode,channel,direction,options) VALUES (?,?,?,?,?)",
            (SERVICE_ID, "AGC", "P", direction, _policy_options(enum)),
        )
    db.execute(
        "INSERT INTO serv_energy_manager_device (service_id,device_id,options) " "VALUES (?,?,?)",
        (SERVICE_ID, DEVICE_ID, _device_options()),
    )
    db.execute(
        "INSERT INTO serv_energy_manager_point "
        "(id,service_id,scope,device_id,point_role,channel,options) "
        "VALUES (?,?,?,?,?,?,?)",
        ("em-point-1", SERVICE_ID, "DEVICE", DEVICE_ID, "p_meas", "P", _point_options()),
    )
    db.execute(
        "INSERT INTO serv_energy_manager_point "
        "(id,service_id,scope,device_id,point_role,channel,options) "
        "VALUES (?,?,?,?,?,?,?)",
        ("em-point-2", SERVICE_ID, "DEVICE", DEVICE_ID, "p_set", "P", _write_point_options()),
    )


@pytest.fixture
def seeded_db(migrated_seed: Path, tmp_path: Path) -> sqlite3.Connection:
    database = tmp_path / "em.sqlite3"
    database.write_bytes(migrated_seed.read_bytes())
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("BEGIN IMMEDIATE")
    _install_valid_service(db)
    db.commit()
    yield db
    db.close()


def test_valid_service_assembles_full_typed_snapshot(seeded_db: sqlite3.Connection) -> None:
    config = assemble_energy_manager(seeded_db, SERVICE_ID)
    assert config.service_id == SERVICE_ID
    assert config.farm_id == FARM_ID
    assert config.enabled is True
    assert config.service.port == 50061
    # 零字节 startup_control_policy 是合法默认消息：全禁用启动许可。
    assert config.service.startup_control_policy.ByteSize() == 0
    assert len(config.control_modes) == 1
    assert config.control_modes[0].mode == energy_pb.CONTROL_MODE_AGC
    assert len(config.allocation_policies) == 2
    assert {p.direction for p in config.allocation_policies} == {
        config_pb.ENERGY_DIRECTION_UP,
        config_pb.ENERGY_DIRECTION_DOWN,
    }
    assert len(config.device_bindings) == 1
    assert config.device_bindings[0].model_id == MODEL_ID
    assert len(config.point_bindings) == 2
    roles = {p.point_role for p in config.point_bindings}
    assert roles == {"p_meas", "p_set"}
    meas = next(p for p in config.point_bindings if p.point_role == "p_meas")
    setter = next(p for p in config.point_bindings if p.point_role == "p_set")
    assert meas.business_point_id == BUSINESS_POINT
    assert setter.commander_point_id == "commander-point-p"


def test_mode_key_mismatch_is_rejected(seeded_db: sqlite3.Connection) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_mode SET options=? WHERE control_mode='AGC'",
        (_mode_options(energy_pb.CONTROL_MODE_AVC),),
    )
    with pytest.raises(ValueError, match="mode key"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_enabled_mode_requires_declared_target_source_and_control_law(
    seeded_db: sqlite3.Connection,
) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_mode SET options=? WHERE control_mode='AGC'",
        (
            _mode_options(
                target_source=config_pb.ENERGY_TARGET_SOURCE_UNSPECIFIED,
            ),
        ),
    )
    with pytest.raises(ValueError, match="target source"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_up_down_cycle_mismatch_is_rejected(seeded_db: sqlite3.Connection) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_policy SET options=? WHERE direction='DOWN'",
        (_policy_options(config_pb.ENERGY_DIRECTION_DOWN, cycle_s=99.0),),
    )
    with pytest.raises(ValueError, match="cycles differ"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_mandatory_permission_trigger_cannot_be_disabled(
    seeded_db: sqlite3.Connection,
) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_policy SET options=? WHERE direction='UP'",
        (
            _policy_options(
                config_pb.ENERGY_DIRECTION_UP,
                triggers=(config_pb.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,),
            ),
        ),
    )
    with pytest.raises(ValueError, match="safety trigger"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_duplicate_event_triggers_are_rejected(seeded_db: sqlite3.Connection) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_policy SET options=? WHERE direction='UP'",
        (
            _policy_options(
                config_pb.ENERGY_DIRECTION_UP,
                triggers=(
                    config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
                    config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
                ),
            ),
        ),
    )
    with pytest.raises(ValueError, match="duplicate"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_device_crossing_the_service_farm_is_rejected(
    seeded_db: sqlite3.Connection,
) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_device SET options=? WHERE device_id=?",
        (
            config_pb.EnergyDeviceBinding(
                device_id=DEVICE_ID,
                model_id=MODEL_ID,
                farm_id="farm-a",
                dispatch_policy_p="participate",
                dispatch_policy_q="read_only",
                capability=_capability(),
                command_p=_command_p(),
            ).SerializeToString(deterministic=True),
            DEVICE_ID,
        ),
    )
    with pytest.raises(ValueError, match="Farm"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_point_type_or_unit_mismatch_is_rejected(seeded_db: sqlite3.Connection) -> None:
    seeded_db.execute(
        "UPDATE serv_energy_manager_point SET options=? WHERE id='em-point-1'",
        (
            config_pb.EnergyPointBinding(
                device_id=DEVICE_ID,
                point_role="p_meas",
                business_point_id=BUSINESS_POINT,
                data_type="float64",
                unit="degree",
                scope="DEVICE",
                channel=energy_pb.CONTROL_CHANNEL_P,
            ).SerializeToString(deterministic=True),
        ),
    )
    with pytest.raises(ValueError, match="type or unit"):
        assemble_energy_manager(seeded_db, SERVICE_ID)


def test_invalid_energy_manager_graph_rolls_back_the_whole_update(
    migrated_seed: Path, tmp_path: Path
) -> None:
    database = tmp_path / "writer.sqlite3"
    database.write_bytes(migrated_seed.read_bytes())
    writer = ConfigurationWriter(database)
    from contracts import configuration_pb2 as pb

    request = pb.UpdateResourcesRequest(
        request_id="em-atomic-rollback",
        mutations=[
            pb.ResourceMutation(
                action=pb.MUTATION_CREATE,
                key=pb.ResourceKey(
                    type=pb.RESOURCE_SERV_ENERGY_MANAGER,
                    key_fields=[
                        pb.ScalarField(
                            column="id",
                            value=common.ScalarValue(string_value=SERVICE_ID),
                        )
                    ],
                ),
                record=pb.ResourceRecord(
                    type=pb.RESOURCE_SERV_ENERGY_MANAGER,
                    fields=[
                        pb.ScalarField(
                            column=name,
                            value=value,
                        )
                        for name, value in [
                            ("name", common.ScalarValue(string_value="em-test")),
                            (
                                "configuration_id",
                                common.ScalarValue(string_value="configuration"),
                            ),
                            ("farm_id", common.ScalarValue(string_value=FARM_ID)),
                            ("hostname", common.ScalarValue(string_value="em-test")),
                            ("bind_host", common.ScalarValue(string_value="127.0.0.1")),
                            ("port", common.ScalarValue(uint64_value=50061)),
                            ("enabled", common.ScalarValue(bool_value=True)),
                            (
                                "redis_endpoint",
                                common.ScalarValue(string_value="redis:6379"),
                            ),
                            (
                                "commander_endpoint",
                                common.ScalarValue(string_value="commander:50051"),
                            ),
                            ("t_config_rpc_s", common.ScalarValue(double_value=10.0)),
                            ("t_send_s", common.ScalarValue(double_value=1.0)),
                            ("t_rpc_s", common.ScalarValue(double_value=5.0)),
                            ("t_query_s", common.ScalarValue(double_value=2.0)),
                            ("t_state_s", common.ScalarValue(double_value=3.0)),
                            ("batch_size", common.ScalarValue(uint64_value=64)),
                            (
                                "stream_buffer_size",
                                common.ScalarValue(uint64_value=256),
                            ),
                            (
                                "max_subscriptions",
                                common.ScalarValue(uint64_value=8),
                            ),
                            (
                                "startup_control_policy",
                                common.ScalarValue(bytes_value=b""),
                            ),
                        ]
                    ],
                ),
            ),
            pb.ResourceMutation(
                action=pb.MUTATION_CREATE,
                key=pb.ResourceKey(
                    type=pb.RESOURCE_SERV_ENERGY_MANAGER_MODE,
                    key_fields=[
                        pb.ScalarField(
                            column="service_id",
                            value=common.ScalarValue(string_value=SERVICE_ID),
                        ),
                        pb.ScalarField(
                            column="control_mode",
                            value=common.ScalarValue(string_value="AGC"),
                        ),
                    ],
                ),
                record=pb.ResourceRecord(
                    type=pb.RESOURCE_SERV_ENERGY_MANAGER_MODE,
                    fields=[
                        pb.ScalarField(
                            column="options",
                            value=common.ScalarValue(bytes_value=_mode_options()),
                        )
                    ],
                ),
            ),
            pb.ResourceMutation(
                action=pb.MUTATION_CREATE,
                key=pb.ResourceKey(
                    type=pb.RESOURCE_SERV_ENERGY_MANAGER_POLICY,
                    key_fields=[
                        pb.ScalarField(
                            column="service_id",
                            value=common.ScalarValue(string_value=SERVICE_ID),
                        ),
                        pb.ScalarField(
                            column="control_mode",
                            value=common.ScalarValue(string_value="AGC"),
                        ),
                        pb.ScalarField(
                            column="channel", value=common.ScalarValue(string_value="P")
                        ),
                        pb.ScalarField(
                            column="direction",
                            value=common.ScalarValue(string_value="UP"),
                        ),
                    ],
                ),
                record=pb.ResourceRecord(
                    type=pb.RESOURCE_SERV_ENERGY_MANAGER_POLICY,
                    fields=[
                        pb.ScalarField(
                            column="options",
                            value=common.ScalarValue(
                                bytes_value=_policy_options(
                                    config_pb.ENERGY_DIRECTION_UP,
                                    triggers=(config_pb.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,),
                                )
                            ),
                        )
                    ],
                ),
            ),
        ],
    )
    with pytest.raises(ValueError, match="safety trigger"):
        writer.update(request)
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as check:
        remaining = check.execute(
            "SELECT COUNT(*) FROM serv_energy_manager WHERE id=?", (SERVICE_ID,)
        ).fetchone()[0]
    assert remaining == 0  # 非法 EnergyManager 配置整笔回滚，不残留部分对象
