Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 406, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 396, in main
    create(options.source, options.output, options.devices)
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 372, in create
    _levels(db)
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 58, in _levels
    source = _row(db, "SELECT * FROM task_delivery WHERE id='power_history_sim'")
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 37, in _row
    raise ValueError(f"standard E2E baseline is missing required data: {sql}")
ValueError: standard E2E baseline is missing required data: SELECT * FROM task_delivery WHERE id='power_history_sim'
