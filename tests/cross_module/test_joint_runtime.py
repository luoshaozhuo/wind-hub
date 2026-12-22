"""联验供给的地址、任务和隔离约束。"""

import sqlite3
from contextlib import closing

import pytest

from contracts.energy_evaluator_config_pb2 import EnergyEvaluatorServiceConfig
from tests.support.joint_runtime import check_listeners, install_evaluation

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


def test_gateway_bindings_are_per_container() -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE inst_device(id, protocol);
            CREATE TABLE task_gateway(id, gateway_id, device_id, listen_host, listen_port, enabled);
            INSERT INTO inst_device VALUES ('a','modbus'), ('b','iec104');
            INSERT INTO task_gateway VALUES
              ('first','g1','a','192.0.2.10',15021,1),
              ('second','g2','b','192.0.2.11',15021,1);
        """)
        assert check_listeners(db, "g1", ["192.0.2.10"]) == ["g1 first modbus 192.0.2.10:15021"]
        with pytest.raises(ValueError, match="not assigned"):
            check_listeners(db, "g2", ["192.0.2.10"])
        with pytest.raises(ValueError, match="missing"):
            check_listeners(db, "absent", ["192.0.2.10"])
        db.execute(
            "UPDATE task_gateway SET gateway_id='g1',listen_host='0.0.0.0' WHERE id='second'"
        )
        with pytest.raises(ValueError, match="duplicate"):
            check_listeners(db, "g1", ["192.0.2.10"])


def test_reject_empty_or_unbound_evaluator_before_install() -> None:
    config = EnergyEvaluatorServiceConfig(enabled=True, service_id="ee-main", farm_id="farm")
    config.options.result_path = "/var/lib/windhub/ee/results.db"
    with closing(sqlite3.connect(":memory:")) as db:
        with pytest.raises(ValueError, match="require enabled"):
            install_evaluation(db, config.SerializeToString(deterministic=True))
        config.sources.add(delivery_id="delivery")
        config.tasks.add(service_id="other", enabled=True, start_on_boot=True)
        with pytest.raises(ValueError, match="require enabled"):
            install_evaluation(db, config.SerializeToString(deterministic=True))
        config.tasks[0].service_id = "ee-main"
        db.execute("CREATE TABLE serv_sink(id,configuration_id,farm_id,enabled)")
        db.execute(
            "CREATE TABLE task_delivery(id,sink_service_id,enabled,delivery_mode,data_level)"
        )
        with pytest.raises(ValueError, match="active same-farm business delivery"):
            install_evaluation(db, config.SerializeToString(deterministic=True))
        db.executescript("""
            INSERT INTO serv_sink VALUES('sink','cfg','farm',1);
            INSERT INTO task_delivery VALUES('delivery','sink',1,'reliable','business');
            CREATE TABLE serv_energy_manager(id,configuration_id,farm_id,enabled);
            INSERT INTO serv_energy_manager VALUES('manager','cfg','other',1);
        """)
        config.options.energy_manager_id = "manager"
        with pytest.raises(ValueError, match="active same-farm manager"):
            install_evaluation(db, config.SerializeToString(deterministic=True))
        config.options.result_path = "/var/lib/windhub/ee/../outside"
        with pytest.raises(ValueError, match="require enabled"):
            install_evaluation(db, config.SerializeToString(deterministic=True))
