"""``run_cv`` for ConGen with raw negatives, in a process where any oracle use is an error.

    PYTHONPATH=. python -m apps.sosym_r2.raw_ne_fold <config> -o <dir> --folds K

With ``neg_mode = "raw"`` GenerateNE negates each negative example in full, so learning needs
neither the oracle nor a consistency check to build the negatives. Counters alone could miss
a call nobody counts; here the oracle's two answers and the two things GenerateNE needs for a
check raise instead, so a fold that finishes made none. Arguments are ``run_cv``'s.
"""
from __future__ import annotations

from apps import run_cv
from conacq.algorithms.acqmss import generate_ne
from conacq.oracle.fm.oracle import FMOracle


class OracleUsed(RuntimeError):
    """The run asked the oracle, or minimized a negative example."""


def _refuse(what: str):
    def refused(*_args, **_kwargs):
        raise OracleUsed(f'{what} called in a run that must not use the oracle')
    return refused


def forbid_oracle() -> None:
    FMOracle.is_valid = _refuse('FMOracle.is_valid')
    FMOracle.complete_configuration = _refuse('FMOracle.complete_configuration')
    generate_ne.build_checker = _refuse('build_checker of GenerateNE')
    generate_ne.QuickXPlain = _refuse('QuickXPlain of GenerateNE')


def main() -> None:
    forbid_oracle()
    run_cv.main()


if __name__ == '__main__':
    main()
