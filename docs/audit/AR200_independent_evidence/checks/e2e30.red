Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 406, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 396, in main
    create(options.source, options.output, options.devices)
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 374, in create
    _fleet(db, count)
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 214, in _fleet
    _insert(
  File "/home/luo/wind-hub/tests/support/prepare_e2e_supply.py", line 53, in _insert
    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", values)
sqlite3.OperationalError: table inst_device has no column named group
