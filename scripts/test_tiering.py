"""Shared test-tier selection logic for the dev/gate split.

This module is the single implementation used by both
``scripts/dev-test.sh`` (development loops) and the tiering unit tests
(``tests/test_test_tiering.py``). ``scripts/gate-test.sh`` deliberately
does not consult it: the gate tier is the full suite.

Gate tier (never runs during development iterations): every test file
matching ``GATE_FILE_PATTERNS`` plus any test carrying a marker in
``GATE_MARKERS`` (the marker half is enforced by the dev runner through
``DEV_MARKER_EXPR``).

CLI: ``python -m scripts.test_tiering plan [--git] [--root PATH] [-- PATH...]``
prints ``SELECTED <path>`` / ``EXCLUDED <path>`` lines.
"""

from __future__ import annotations

import fnmatch
from pathlib import Path
import subprocess
import sys
from typing import Sequence

GATE_MARKERS: tuple[str, ...] = ("chaos", "gauntlet", "perf")
DEV_MARKER_EXPR: str = "not chaos and not gauntlet and not perf"

# path patterns (posix, repo-relative) classified gate-tier by category:
# - chaos/fuzzing: multiprocess contention, SIGKILL recovery, seeded fuzzing
# - battle gauntlet: five-archetype lifecycle gauntlet (gauntlet+perf markers)
# - scale/phase22 gating: scale-benchmark harness and phase22 perf budgets
# - e2e smoke: end-to-end smoke runner tests
# - cross-platform gauntlet: OS/lock matrix tests
GATE_FILE_PATTERNS: tuple[str, ...] = (
    "tests/test_chaos_and_fuzzing.py",
    "tests/test_battle_gauntlet.py",
    "tests/test_phase22_perf_budgets.py",
    "tests/test_scale_*.py",
    "tests/test_e2e_smoke_runner.py",
    "tests/test_cross_platform_and_locks.py",
)


def _posix(path: str) -> str:
    clean = path.strip().replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    return clean


def _path_part(node_or_path: str) -> str:
    return _posix(node_or_path).split("::", 1)[0]


def is_gate_path(node_or_path: str) -> bool:
    """Return True when the path (or ``path::node`` id) is gate-tier."""
    path = _path_part(node_or_path)
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in GATE_FILE_PATTERNS)


def gate_reason(node_or_path: str) -> str:
    """Return the gate-tier reason for a path, or an empty string."""
    path = _path_part(node_or_path)
    if fnmatch.fnmatchcase(path, "tests/test_chaos_and_fuzzing.py"):
        return "chaos/fuzzing"
    if fnmatch.fnmatchcase(path, "tests/test_battle_gauntlet.py"):
        return "battle gauntlet"
    if fnmatch.fnmatchcase(path, "tests/test_phase22_perf_budgets.py"):
        return "scale/phase22 perf gating"
    if fnmatch.fnmatchcase(path, "tests/test_scale_*.py"):
        return "scale-benchmark"
    if fnmatch.fnmatchcase(path, "tests/test_e2e_smoke_runner.py"):
        return "e2e smoke"
    if fnmatch.fnmatchcase(path, "tests/test_cross_platform_and_locks.py"):
        return "cross-platform gauntlet"
    return ""


def discover_test_files(root: Path) -> list[str]:
    """Return sorted repo-relative posix paths of every tests/test_*.py file."""
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return []
    return sorted(
        p.relative_to(root).as_posix() for p in tests_dir.glob("test_*.py") if p.is_file()
    )


def gate_files(test_files: Sequence[str]) -> list[str]:
    """Return the gate-tier subset of test_files, in input order."""
    return [p for p in test_files if is_gate_path(p)]


def dev_files(test_files: Sequence[str]) -> list[str]:
    """Return the dev-tier subset of test_files, in input order."""
    return [p for p in test_files if not is_gate_path(p)]


def _module_dotted(posix_path: str) -> str:
    clean = posix_path
    if clean.startswith("src/"):
        clean = clean[4:]
    if clean.endswith("/__init__.py"):
        clean = clean[: -len("/__init__.py")]
    elif clean.endswith(".py"):
        clean = clean[:-3]
    return clean.replace("/", ".")


def _tests_matching(root: Path, test_files: Sequence[str], needles: Sequence[str]) -> list[str]:
    """Return test files whose source text contains any needle string."""
    hits: list[str] = []
    for rel in test_files:
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(needle and needle in text for needle in needles):
            hits.append(rel)
    return hits


def tests_for_changed(
    changed_paths: Sequence[str], root: Path
) -> tuple[list[str], list[str]]:
    """Map changed repo-relative paths to (selected dev tests, excluded gate files).

    Mapping rules, in order: an explicit test file maps to itself; a src
    python file maps to tests importing its dotted module; a template or
    scripts file maps to tests referencing its path; anything else (or a
    source change with no referencing test) falls back to the full dev
    tier. An empty change list selects the full dev tier.
    """
    all_tests = discover_test_files(root)
    excluded: set[str] = set(gate_files(all_tests))
    selected: set[str] = set()
    fallback_all = not changed_paths

    for raw in changed_paths:
        changed = _posix(raw)
        base = _path_part(changed)
        if base in all_tests:
            if is_gate_path(base):
                excluded.add(base)
            elif "::" in changed:
                selected.add(changed)
            else:
                selected.add(base)
            continue
        if base.startswith("tests/") and base.endswith(".py"):
            # a test file not yet discoverable (e.g. deleted): still classify it
            if is_gate_path(base):
                excluded.add(base)
            else:
                selected.add(changed)
            continue
        if base.startswith("src/") and base.endswith(".py"):
            dotted = _module_dotted(base)
            parent, _, stem = dotted.rpartition(".")
            needles = [dotted, f"from {parent} import {stem}" if parent else dotted]
            hits = [h for h in _tests_matching(root, all_tests, needles) if not is_gate_path(h)]
            if hits:
                selected.update(hits)
            else:
                fallback_all = True
            continue
        needles = [base]
        if "/" in base:
            needles.append(base.rsplit("/", 1)[-1])
        hits = [h for h in _tests_matching(root, all_tests, needles) if not is_gate_path(h)]
        if hits:
            selected.update(hits)
        else:
            fallback_all = True

    if fallback_all:
        selected.update(dev_files(all_tests))
    selected.difference_update(excluded)
    # drop node ids whose file is gate-tier (defensive; exclusions win)
    selected = {s for s in selected if not is_gate_path(s)}
    # an explicitly chosen gate path stays visibly excluded
    for raw in changed_paths:
        if is_gate_path(raw):
            excluded.add(_path_part(raw))
    return sorted(selected), sorted(excluded)


def git_changed_paths(root: Path) -> list[str]:
    """Return tracked-diff plus untracked repo-relative paths for root."""

    def _run(args: list[str]) -> list[str]:
        proc = subprocess.run(args, cwd=root, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            return []
        return [line.strip() for line in proc.stdout.splitlines() if line.strip()]

    changed = _run(["git", "diff", "--name-only", "HEAD"])
    changed += _run(["git", "ls-files", "--others", "--exclude-standard"])
    seen: set[str] = set()
    out: list[str] = []
    for path in changed:
        key = _posix(path)
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path.cwd()
    use_git = False
    paths: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            paths.extend(args[i + 1 :])
            break
        if arg == "--git":
            use_git = True
        elif arg == "--root" and i + 1 < len(args):
            i += 1
            root = Path(args[i])
        elif arg in ("plan",):
            pass
        else:
            paths.append(arg)
        i += 1
    if use_git and not paths:
        paths = git_changed_paths(root)
    selected, excluded = tests_for_changed(paths, root)
    for rel in excluded:
        reason = gate_reason(rel)
        suffix = f" ({reason})" if reason else ""
        print(f"EXCLUDED {rel}{suffix}")
    for rel in selected:
        print(f"SELECTED {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
