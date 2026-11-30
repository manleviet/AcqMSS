"""Characterization tests pinning the T1 Task-family invariants for conacq's tasks.

Tasks are immutable pure-data units-of-work. The framework-only invariants
(TaskInput validation/factories, cf(), deep-freeze mechanism) live in
../explanation/tests/test_task_immutability.py; the cases here involve conacq's
ConGenTask/QuAcqTask and need both packages present.
"""
import dataclasses

import pytest

from explanation.models.task_preparation import Task, DiagnosisTask
# Aliased with leading underscore so pytest does not try to collect this
# "Test*"-named data class as a test case.
from explanation.models.task_preparation import TestCaseTask as _TestCaseTask
from conacq.algorithms.acqmss.task_preparation import ConGenTask
from conacq.algorithms.quacq.task_preparation import QuAcqTask


# --- Deep-frozen contract: rebinding a field raises, and the list-valued fields
#     are tuples so mutating their contents raises too (the deep-immutability
#     mechanism is pinned by test_t11_purity_guards::test_task_is_deeply_frozen). ---

@pytest.mark.parametrize("task_cls", [DiagnosisTask, _TestCaseTask, ConGenTask, QuAcqTask])
def test_task_rebind_raises(task_cls):
    task = task_cls()
    with pytest.raises(dataclasses.FrozenInstanceError):
        task.set_c = [1, 2, 3]


# --- Hierarchy: every task is a Task; test-case tasks are TestCaseTask ---

def test_hierarchy():
    assert issubclass(DiagnosisTask, Task)
    assert issubclass(_TestCaseTask, Task)
    assert issubclass(ConGenTask, _TestCaseTask)
    assert issubclass(QuAcqTask, DiagnosisTask)
    # ConGen tasks are test-case tasks; QuAcq tasks are not.
    assert isinstance(ConGenTask(), _TestCaseTask)
    assert not isinstance(QuAcqTask(), _TestCaseTask)


# --- QuAcq-specific field survives frozen construction ---

def test_quacq_constraint_clauses_field():
    task = QuAcqTask(constraint_clauses={10: [[1, -2], [3]]})
    assert task.constraint_clauses == {10: ((1, -2), (3,))}  # deep-frozen: nested tuples
    assert task.set_c == ()  # default (deep-frozen: fields are tuples)
