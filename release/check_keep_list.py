#!/usr/bin/env python3
"""Check a keep-list before anything is carved from it.

    python3 release/check_keep_list.py <target>|<path/to/keep-list>

Two failures, each named:

1. **A dead entry**: a pattern that matches no file in ``git ls-files``. carve.sh matches by
   prefix and used to check only the total count, so an entry for a deleted file passed
   silently -- four did after ``3163d3f`` moved test files to ../explanation.
2. **A missing import**: a kept ``.py`` file imports a module of this repository that the
   keep-list does not keep. Caught here, the omission is a line of output; caught in the
   carved artifact, it is an ImportError a reader meets first.

An import that one of the target's own patches removes is not counted: carve.sh applies
those patches to the copy, so the import never reaches the artifact.

Imports are read with ``ast``, so imports inside functions count. A bare module name is also
looked up beside the importer, for the scripts that put their own directory on sys.path.
"""
from __future__ import annotations

import ast
import subprocess
import sys
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def read_patterns(keep_list: Path) -> list[str]:
    return [line.rstrip("\n") for line in keep_list.read_text().splitlines()
            if line.strip() and not line.startswith("#")]


def _selected(patterns: list[str], files: list[str]) -> list[str]:
    return [f for f in files if any(f == p or f.startswith(p) for p in patterns)]


def dead_entries(patterns: list[str], files: list[str]) -> list[str]:
    return [p for p in patterns if not any(f == p or f.startswith(p) for f in files)]


def _module_file(dotted: str, files: set[str]) -> str | None:
    base = dotted.replace(".", "/")
    for candidate in (f"{base}.py", f"{base}/__init__.py"):
        if candidate in files:
            return candidate
    return None


def _imported_files(path: str, source: str, files: set[str]) -> set[str]:
    try:
        with warnings.catch_warnings():      # a kept file's own escape warnings
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
    except SyntaxError:
        return set()
    package = path.rsplit("/", 1)[0].replace("/", ".") if "/" in path else ""
    if path.endswith("/__init__.py"):
        package = path[: -len("/__init__.py")].replace("/", ".")
    found: set[str] = set()

    def add(dotted: str) -> None:
        # The module itself, and every package on the way to it.
        parts = dotted.split(".")
        for i in range(1, len(parts) + 1):
            hit = _module_file(".".join(parts[:i]), files)
            if hit:
                found.add(hit)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
                if "." not in alias.name and package:
                    add(f"{package}.{alias.name}")      # sibling module on sys.path
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                anchor = package.split(".")
                anchor = anchor[: len(anchor) - (node.level - 1)] if node.level > 1 else anchor
                base = ".".join(anchor + ([node.module] if node.module else []))
            else:
                base = node.module or ""
                if base and "." not in base and package:
                    add(f"{package}.{base}")            # sibling module on sys.path
            add(base)
            for alias in node.names:
                add(f"{base}.{alias.name}")
    found.discard(path)
    return found


def removed_lines(patches_dir: Path | None) -> dict[str, list[str]]:
    """Per file, the lines the target's patches remove. carve.sh applies the patches
    after copying, so an import a patch removes never reaches the artifact."""
    out: dict[str, list[str]] = {}
    if patches_dir is None or not patches_dir.is_dir():
        return out
    for patch in sorted(patches_dir.glob("*.patch")):
        current = None
        for line in patch.read_text(errors="replace").splitlines():
            if line.startswith("--- a/"):
                current = line[len("--- a/"):]
            elif line.startswith("-") and not line.startswith("---") and current:
                out.setdefault(current, []).append(line[1:])
    return out


def _removed_by_patch(importer: str, module: str, removed: dict[str, list[str]]) -> bool:
    name = Path(module).stem if not module.endswith("/__init__.py") else Path(module).parent.name
    return any("import" in line and name in line for line in removed.get(importer, []))


def missing_imports(patterns: list[str], files: list[str], repo: Path = REPO,
                    patches_dir: Path | None = None) -> list[str]:
    tracked = set(files)
    kept = set(_selected(patterns, files))
    removed = removed_lines(patches_dir)
    out = []
    for path in sorted(f for f in kept if f.endswith(".py")):
        source = (repo / path).read_text(errors="replace")
        for module in sorted(_imported_files(path, source, tracked) - kept):
            if not _removed_by_patch(path, module, removed):
                out.append(f"{path} imports {module}, which the keep-list does not keep")
    return out


def check(keep_list: Path, files: list[str], repo: Path = REPO) -> list[str]:
    patterns = read_patterns(keep_list)
    problems = [f"dead entry (matches no tracked file): {p}"
                for p in dead_entries(patterns, files)]
    return problems + missing_imports(patterns, files, repo, keep_list.parent / "patches")


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    arg = Path(argv[0])
    keep_list = arg if arg.is_file() else REPO / "release" / argv[0] / "keep-list"
    if not keep_list.is_file():
        print(f"no keep-list at {keep_list}", file=sys.stderr)
        return 2
    files = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True,
                           check=True).stdout.splitlines()
    problems = check(keep_list, files)
    for p in problems:
        print(f"  {p}", file=sys.stderr)
    if problems:
        print(f"{len(problems)} keep-list problem(s) in {keep_list}", file=sys.stderr)
        return 1
    print(f"  keep-list check: {len(read_patterns(keep_list))} entries, none dead, "
          f"no missing import")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
