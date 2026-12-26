"""验证标准 SQLite 经 Configuration DTO 到可靠 Delivery 的实际取值。"""

from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from sink_service.infrastructure.worker_process import SinkDataWorker

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


def test_history_delivery_uses_bounded_seed_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(tmp_path))
    seed = Path(__file__).resolve().parents[2] / "deploy/windhub_configuration.sqlite3"
    config = ConfigurationReader(seed).get_runtime_config(pb.SERVICE_SINK, "sink-main")
    source = ConfigSource(config_hash=config.config_hash, config=config)
    worker = SinkDataWorker(source, "reliable")
    settings = worker._reliable["power_history_sim-wtg_sim_physical"]._reliable
    assert settings["pull_max_messages"] == 1024
    assert settings["pull_max_bytes"] == 16 * 1024 * 1024
    assert settings["pull_max_wait_ms"] == 100
    assert settings["replay_max_rate_per_second"] == 900
    assert (settings["retry_base_ms"], settings["retry_max_ms"]) == (1000, 10000)
    assert settings["write_timeout_ms"] == 2000

    fields = config.sink.service_parameters.fields
    size = next(item for item in fields if item.column == "pull_max_bytes")
    size.value.sint64_value = settings["pull_max_messages"]
    with pytest.raises(ValueError, match="pull_max_bytes"):
        SinkDataWorker(source, "reliable")
