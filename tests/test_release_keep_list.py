"""The keep-list check carve.sh runs first: no dead entry, no missing import."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "release"))

import check_keep_list as ck  # noqa: E402

DELETED_IN_3163D3F = {
    "tests/resources/incomplete_catalog.cnf",
    "tests/resources/prod_1_1.cnf",
    "tests/resources/smartwatch_inconsistent.fide",
    "tests/test_transformations_characterization.py",
}


@pytest.fixture(scope="module")
def tracked() -> list[str]:
    return subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True,
                          check=True).stdout.splitlines()


def test_an_entry_that_matches_nothing_fails_and_is_named(tmp_path, tracked):
    keep = tmp_path / "keep-list"
    keep.write_text("# header\nconacq/__init__.py\ntests/no_such_file.py\n")
    assert ck.dead_entries(ck.read_patterns(keep), tracked) == ["tests/no_such_file.py"]


def test_the_r2_keep_list_passes(tracked):
    problems = ck.check(REPO / "release" / "sosym-r2" / "keep-list", tracked, REPO)
    assert problems == []


def test_the_r1_keep_list_fails_at_head_on_exactly_its_dead_entries(tracked):
    dead = ck.dead_entries(ck.read_patterns(REPO / "release" / "sosym-r1" / "keep-list"),
                           tracked)
    assert set(dead) == DELETED_IN_3163D3F | {"conacq/config/", "conacq/fm/"}


def test_the_r2_keep_list_drops_the_four_files_deleted_in_3163d3f():
    patterns = set(ck.read_patterns(REPO / "release" / "sosym-r2" / "keep-list"))
    assert not patterns & DELETED_IN_3163D3F


def test_a_kept_file_importing_an_unkept_module_fails_and_names_it(tmp_path, tracked):
    keep = tmp_path / "keep-list"
    # conacq/eval/accuracy.py is kept; conacq/eval/metrics.py, which it imports, is not.
    keep.write_text("conacq/__init__.py\nconacq/eval/__init__.py\nconacq/eval/accuracy.py\n")
    missing = ck.missing_imports(ck.read_patterns(keep), tracked, REPO)
    assert any(m.startswith("conacq/eval/accuracy.py imports conacq/eval/metrics.py")
               for m in missing), missing


def test_the_cli_exits_non_zero_on_a_dead_entry(tmp_path):
    target = tmp_path / "t"
    target.mkdir()
    (target / "keep-list").write_text("conacq/__init__.py\nnope/\n")
    out = subprocess.run([sys.executable, str(REPO / "release" / "check_keep_list.py"),
                          str(target / "keep-list")], cwd=REPO, capture_output=True, text=True)
    assert out.returncode == 1 and "nope/" in out.stderr
