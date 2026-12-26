FFFFFFFFFFFF                                                             [100%]
=================================== FAILURES ===================================
______ test_restore_requires_task_guards[False-immutable-task_collector] _______
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
_______ test_restore_requires_task_guards[False-immutable-task_delivery] _______
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
________ test_restore_requires_task_guards[False-retain-task_collector] ________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
________ test_restore_requires_task_guards[False-retain-task_delivery] _________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
_______ test_restore_requires_task_guards[False-retired-task_collector] ________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
________ test_restore_requires_task_guards[False-retired-task_delivery] ________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
_______ test_restore_requires_task_guards[True-immutable-task_collector] _______
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
_______ test_restore_requires_task_guards[True-immutable-task_delivery] ________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
________ test_restore_requires_task_guards[True-retain-task_collector] _________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
_________ test_restore_requires_task_guards[True-retain-task_delivery] _________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
________ test_restore_requires_task_guards[True-retired-task_collector] ________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
________ test_restore_requires_task_guards[True-retired-task_delivery] _________
tests/configuration_service/resources/test_restore_mutation_safety.py:280: in test_restore_requires_task_guards
    with pytest.raises(ValueError, match="task history trigger"):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   Failed: DID NOT RAISE <class 'ValueError'>
=========================== short test summary info ============================
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[False-immutable-task_collector]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[False-immutable-task_delivery]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[False-retain-task_collector]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[False-retain-task_delivery]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[False-retired-task_collector]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[False-retired-task_delivery]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[True-immutable-task_collector]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[True-immutable-task_delivery]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[True-retain-task_collector]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[True-retain-task_delivery]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[True-retired-task_collector]
FAILED tests/configuration_service/resources/test_restore_mutation_safety.py::test_restore_requires_task_guards[True-retired-task_delivery]
12 failed, 7 deselected in 1.32s
