"""Public-readiness hygiene checks for a clean-clone-safe tree."""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_gitignore_covers_agent_run_state() -> None:
    entries = {
        line.strip()
        for line in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    }
    for required in (".squad/", ".swarm/", ".swarm-worktrees/", "reports/"):
        assert required in entries, f".gitignore is missing {required}"


def test_license_file_exists_and_is_mit() -> None:
    license_path = REPO_ROOT / "LICENSE"
    assert license_path.is_file(), "root LICENSE is missing"
    text = license_path.read_text(encoding="utf-8")
    assert "MIT License" in text
    assert "Permission is hereby granted, free of charge" in text
    assert "xilax79" in text


def test_no_owner_absolute_paths_in_tree() -> None:
    owner_home = "/" + "Users" + "/" + "xilax"
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = [line for line in result.stdout.splitlines() if line]
    assert tracked, "git ls-files returned no tracked files"
    offenders: list[str] = []
    for rel_path in tracked:
        if rel_path == "tests/test_public_readiness.py":
            continue
        path = REPO_ROOT / rel_path
        if not path.is_file():
            continue
        content = path.read_bytes()
        if owner_home.encode() in content:
            offenders.append(rel_path)
    assert not offenders, f"owner absolute home path found in tracked files: {offenders}"

    stale_home = "/" + "Users" + "/" + "old"
    gauntlet = (REPO_ROOT / "scripts/run_battle_gauntlet.py").read_text(encoding="utf-8")
    assert stale_home not in gauntlet
    assert "/home/old-user/brain79" in gauntlet
