F                                                                        [100%]
=================================== FAILURES ===================================
________________ test_generator_group_without_active_collector _________________

config = PosixPath('/tmp/pytest-of-luo/pytest-52/test_generator_group_without_a0/instance.sqlite3')

    def test_generator_group_without_active_collector(config: Path) -> None:
        """停采设备仍保留真实组，不能因此使整个发生器拒绝启动。"""
        with closing(sqlite3.connect(config)) as db:
            db.execute("UPDATE task_collector SET enabled=0 WHERE model_id='wtg_sim_physical'")
            db.commit()
        reader = ConfigurationReader(config)
        runtime = reader.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
        device = next(d for d in runtime.data_generator.devices if d.device_id == "WTG_SIM01")
>       assert device.group == "simulation"
E       AssertionError: assert '' == 'simulation'
E
E         - simulation

tests/cross_module/test_ordered_acquisition.py:339: AssertionError
=========================== short test summary info ============================
FAILED tests/cross_module/test_ordered_acquisition.py::test_generator_group_without_active_collector
1 failed, 11 deselected in 0.23s
