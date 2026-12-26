FFFFFF                                                                   [100%]
=================================== FAILURES ===================================
_____ test_dcems_mode_follows_measured_state[False-False-True-True-1.0-32] _____
tests/data_generator/models/test_turbine.py:242: in test_dcems_mode_follows_measured_state
    from data_generator.application.output_mapping import dcems_work_mode
E   ImportError: cannot import name 'dcems_work_mode' from 'data_generator.application.output_mapping' (/home/luo/wind-hub/src/data_generator/application/output_mapping.py)
_____ test_dcems_mode_follows_measured_state[False-False-True-True-0.0-4] ______
tests/data_generator/models/test_turbine.py:242: in test_dcems_mode_follows_measured_state
    from data_generator.application.output_mapping import dcems_work_mode
E   ImportError: cannot import name 'dcems_work_mode' from 'data_generator.application.output_mapping' (/home/luo/wind-hub/src/data_generator/application/output_mapping.py)
____ test_dcems_mode_follows_measured_state[False-False-True-False-20.0-2] _____
tests/data_generator/models/test_turbine.py:242: in test_dcems_mode_follows_measured_state
    from data_generator.application.output_mapping import dcems_work_mode
E   ImportError: cannot import name 'dcems_work_mode' from 'data_generator.application.output_mapping' (/home/luo/wind-hub/src/data_generator/application/output_mapping.py)
_____ test_dcems_mode_follows_measured_state[False-False-False-True-1.0-2] _____
tests/data_generator/models/test_turbine.py:242: in test_dcems_mode_follows_measured_state
    from data_generator.application.output_mapping import dcems_work_mode
E   ImportError: cannot import name 'dcems_work_mode' from 'data_generator.application.output_mapping' (/home/luo/wind-hub/src/data_generator/application/output_mapping.py)
_____ test_dcems_mode_follows_measured_state[False-True-True-True-1.0-64] ______
tests/data_generator/models/test_turbine.py:242: in test_dcems_mode_follows_measured_state
    from data_generator.application.output_mapping import dcems_work_mode
E   ImportError: cannot import name 'dcems_work_mode' from 'data_generator.application.output_mapping' (/home/luo/wind-hub/src/data_generator/application/output_mapping.py)
______ test_dcems_mode_follows_measured_state[True-True-True-True-1.0-96] ______
tests/data_generator/models/test_turbine.py:242: in test_dcems_mode_follows_measured_state
    from data_generator.application.output_mapping import dcems_work_mode
E   ImportError: cannot import name 'dcems_work_mode' from 'data_generator.application.output_mapping' (/home/luo/wind-hub/src/data_generator/application/output_mapping.py)
=========================== short test summary info ============================
FAILED tests/data_generator/models/test_turbine.py::test_dcems_mode_follows_measured_state[False-False-True-True-1.0-32]
FAILED tests/data_generator/models/test_turbine.py::test_dcems_mode_follows_measured_state[False-False-True-True-0.0-4]
FAILED tests/data_generator/models/test_turbine.py::test_dcems_mode_follows_measured_state[False-False-True-False-20.0-2]
FAILED tests/data_generator/models/test_turbine.py::test_dcems_mode_follows_measured_state[False-False-False-True-1.0-2]
FAILED tests/data_generator/models/test_turbine.py::test_dcems_mode_follows_measured_state[False-True-True-True-1.0-64]
FAILED tests/data_generator/models/test_turbine.py::test_dcems_mode_follows_measured_state[True-True-True-True-1.0-96]
6 failed, 20 deselected in 0.05s
