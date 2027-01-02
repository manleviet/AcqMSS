# AcqMSS: Constraint Acquisition With Maximum Satisfiable Subsets

A research system for automatically acquiring constraints from feature models through **passive/batch learning (CONGEN)** and **interactive learning (QuAcq)** paradigms. Leverages advanced SAT solver algorithms (FastDiag, QuickXPlain, KBDiag, WipeOutR) with HSDAG tree search optimization.

## Quick Start

### Installation

Python **3.11.14** and [uv](https://docs.astral.sh/uv/). The `explanation` package (SAT solver infrastructure) is a second repository, checked out beside this one at tag **v0.1.1**. It is not in `pyproject.toml` or `uv.lock`, so it is installed in a separate step.

```bash
git clone https://github.com/manleviet/AcqMSS.git
git clone --branch v0.1.1 https://github.com/manleviet/explanation.git
cd AcqMSS
git checkout feat/sosym-r2        # the R2 revision, until it is merged into main

uv sync --locked --python 3.11.14 --extra dev --extra baselines --extra baselines-cn2
uv pip install -e ../explanation  # after every `uv sync`, which removes it
```

`uv pip list` shows `explanation 0.1.0`: the `pyproject.toml` at tag v0.1.1 still declares that version.

The lock reproduces the environment used for the R2 results, as rebuilt on 29 December 2026; the versions stored with the baseline results are the same.

Leave out the extras that you do not need:

| For | Extras |
|-----|--------|
| Core runs (ConGen, QuAcq, scoring, tables) | none |
| Rule learners: decision tree, RIPPER | `baselines` |
| Rule learner: CN2 (Orange3, a large install) | `baselines-cn2` |
| Tests | `dev`; the tests of the rule learners are skipped without the two extras above |
| Cost-quality figure | matplotlib, which comes with `baselines-cn2` |

matplotlib is needed only for the cost-quality figure. Without `baselines-cn2`, add it for that one command:

```bash
PYTHONPATH=. uv run --no-sync --with matplotlib python -m apps.sosym_r2.cost_quality_figure
```

Without uv, pip installs the same packages, but not the locked versions:

```bash
python3.11 -m venv .venv
source .venv/bin/activate         # Linux/macOS
pip install -e ".[dev]" -e ../explanation
```

### Run Tests

```bash
PYTHONPATH=. pytest tests/ -v                        # All tests
PYTHONPATH=. pytest tests/test_congen.py -v          # Specific file
PYTHONPATH=. pytest tests/ -k "fastdiag" -v          # Pattern match

# With uv (no PYTHONPATH needed; editable install resolves imports):
uv run --no-sync pytest tests/ -v
```

### Basic Workflow

```bash
# 1. Generate bias from feature model
python -m apps.generate_bias_config data/fms/arcade-game.uvl -v
python -m apps.generate_bias_files data/bias-config/arcade-game.yaml

# 2. Generate test examples (E+/E-)
python -m apps.generate_examples apps/conf/generate_examples_config.toml -v

# 3. Learn constraints (ConGen passive learning)
python -m apps.run_congen apps/conf/run_congen_config.toml -v

# 4. Compare learned KB against oracle
python -m apps.run_compare apps/conf/run_compare_config.toml -v
```

## Two Learning Paradigms

### CONGEN: Passive/Batch Learning

Learn constraints from positive (valid) and negative (invalid) example configurations:

```python
from conacq.algorithms.acqmss import ConGen, ConGenModelBuilder
from conacq.oracle import FMOracle
from explanation.models.task_preparation import TaskInput
from explanation.api import build_checker, SolverBackend

# Build model (no FM dependency)
model = ConGenModelBuilder.from_bias('data/bias/model.json').build()

# Create oracle
oracle = FMOracle('data/fms/model.uvl')

# Prepare task with examples (internally calls GenerateNE)
task = model.prepare_task(TaskInput(positive_test_cases=pos_examples, negative_test_cases=neg_examples), oracle)

# Create checker and run ConGen
checker = build_checker(task, backend=SolverBackend.PYSAT_INCREMENTAL, solver_name='glucose4')
congen = ConGen(checker)
result = congen.acquire(
    set_b=task.set_c,
    set_bg=task.set_b,
    set_tc=task.set_tc,
    set_neg_tv=task.set_neg_tv,
    negation_map=task.negation_map
)
```

**Process**: GenerateNE → ACQMSS (MSS finding) → REDUCE (redundancy elimination)

### QuAcq: Interactive Learning

Learn constraints through interaction with an oracle (user or model):

```python
from conacq.algorithms.quacq import InteractiveLearner

learner = InteractiveLearner.from_files(
    fm_path='data/fms/arcade-game.uvl',
    bias_path='data/bias/arcade-game.json'
)
result = learner.learn(mode='automated', max_queries=1000)
```

**Process**: GenerateQuery → Oracle → Update KB → Repeat → REDUCE

## Key Features

- **CONGEN**: Passive acquisition from examples (divide-and-conquer MSS finding)
- **QuAcq**: Interactive acquisition via membership queries
- **Diagnosis Algorithms**: FastDiag, QuickXPlain, KBDiag, WipeOutR with HSDAG tree search
- **SAT Solvers**: Incremental PySAT (~50x faster), non-incremental, SAT4J
- **Evaluation**: n-fold cross-validation, accuracy/precision/recall/F1, CSV/JSON/LaTeX export

## Feature Models

Seven reference models of increasing complexity:

| Model | Features | Constraints | Cross-tree |
|-------|----------|-------------|------------|
| REAL-FM-7 IDE | 14 | ~20 | 2 |
| arcade-game | 65 | ~60 | 34 |
| fqa | 179 | ~100 | 9 |
| REAL-FM-4 eshop | 291 | ~150 | 21 |
| busybox-1.18.0 | 854 | ~500 | 67 |
| ea2468 | 1,408 | ~800 | 1,281 |
| linux-2.6.33.3 | 6,467 | ~10,000 | 7,650 |

## Project Structure

```
AcqMSS/
├── conacq/                    # Core constraint acquisition package
│   ├── algorithms/            # ACQMSS, CONGEN, REDUCE, GenerateNE
│   │   └── interactive/       # QuAcq, learner, FindScope, FindC
│   ├── bias/                  # Bias generation from feature models
│   ├── example_generators/    # RS, 2-COV, FF + QueryGenerator, ExampleProvider
│   ├── examples/              # Example data structures + I/O utilities
│   ├── oracle/                # role protocols, FMOracle, OracleData/BGData, cached
│   ├── runners/               # ConGenRunner, QuAcqRunner (moved from eval/)
│   └── eval/                  # Accuracy, cross-validation, evaluator
├── apps/                      # CLI applications + TOML configs
├── data/                      # Feature models, bias, examples, results
├── tests/                     # Parameterized test suite
└── docs/                      # Comprehensive documentation

*Note: SAT solver infrastructure (explanation/ + profiling/) is consumed from the canonical `../explanation` package.*
```

## Configuration

All applications use TOML configuration files in `apps/conf/`. See [docs/codebase-summary.md](docs/codebase-summary.md) for details.

## Documentation

| Document | Focus |
|----------|-------|
| [docs/README.md](docs/README.md) | Documentation index and navigation |
| [docs/project-overview-pdr.md](docs/project-overview-pdr.md) | Goals, requirements, success criteria |
| [docs/codebase-summary.md](docs/codebase-summary.md) | Package structure, file inventory, dependencies |
| [docs/code-standards.md](docs/code-standards.md) | Naming, patterns, testing, style guide |
| [docs/system-architecture.md](docs/system-architecture.md) | Components, data flow, design patterns |
| [docs/project-roadmap.md](docs/project-roadmap.md) | Phase progress, timeline, milestones |
| [docs/quacq.md](docs/quacq.md) | QuAcq algorithm documentation (IJCAI 2013) |
| [docs/congen.md](docs/congen.md) | ConGen algorithm documentation (MSS-based acquisition) |

## Publishing the ConGen artifact

The public evaluation artifact (`ConGenEvaluation`) is carved out of this repository.
Before publishing a carve, run the release-hygiene checker **from here, against it**:

```bash
./scripts/check-release-hygiene.sh <path-to-carved-repo>
```

Five checks: four scan the carve's working tree for terminology belonging to unrelated
work, and the fifth scans its full commit history — which the other four cannot, since
`git grep` only sees the working tree, so a repository can pass all four while shipping
in history exactly what they exist to remove.

⚠ The checker lives **here, not in the artifact**. It enumerates the terms it forbids,
so shipping it would make the artifact contain the disclosure the checks exist to
prevent — and, being inside the tree it scanned, it had to exempt itself and reported
green while doing so. Run it before the push; do not copy it into the carve.

## Contributing

1. Follow code standards in `docs/code-standards.md`
2. Add tests for new features
3. Ensure all tests pass: `PYTHONPATH=. pytest tests/ -v`
4. Update documentation in `docs/` if applicable

## License

MIT License. See LICENSE file for details.

## Citation

If you use AcqMSS in your research, please cite:

```bibtex
@software{acqmss2026,
  author = {Leviet, Man},
  title = {AcqMSS: Constraint Acquisition With Maximum Satisfiable Subsets},
  year = {2026},
  url = {https://github.com/manleviet/AcqMSS}
}
```

---

**Version**: 1.0 | **Python**: 3.11.14 | **Status**: Production research system | **Last Updated**: 2026-02-17
