"""Run apps.run_cv exactly as the committed busybox rs_1n fold 0, but stop after GenerateNE.

    python gne_only.py <run_cv args...>
The phase log records GenerateNE's elapsed time and QX checks; the process exits as soon
as prepare_task returns, so AcqMss and Reduce never start.
"""
import sys
from conacq.algorithms.acqmss.congen_model import ConGenModel
from apps import run_cv

original = ConGenModel.prepare_task

def prepare_then_stop(self, *a, **k):
    result = original(self, *a, **k)
    raise SystemExit(0)

ConGenModel.prepare_task = prepare_then_stop
sys.argv = ['run_cv', *sys.argv[1:]]
run_cv.main()
