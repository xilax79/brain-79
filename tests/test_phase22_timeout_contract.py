"""Phase 22 S3 tests: visible timeouts, incremental handoff digest, bounded caches (AC-10..AC-12)."""

from __future__ import annotations

from datetime import date
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

from brain79.config import project_context
from brain79.core.ci_check import run_ci_check
from brain79.core.drift import WorkspaceIndex
import brain79.core.drift as drift_mod
import brain79.core.frontmatter as frontmatter_mod
from brain79.core.git_ops import GitSessionCache, GitTimeoutError
from brain79.core.handoff import write_handoff
from brain79.core.handoff_freshness import compute_code_digest, compute_handoff_freshness
from brain79.core.init_project import init_project
from brain79.core.lint import collect_wiki_lint_results
from brain79.core.navigation import regenerate_index_navigation
from brain79.core.orient import orient_session
from conftest import strip_seeded_foundational_articles


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _setup_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / ".git").mkdir(exist_ok=True)
    _git(path, "init", "-b", "main")
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Test User")
    _git(path, "config", "commit.gpgsign", "false")


def build_timeout_wiki(repo: Path) -> Path:
    """Git repo + minimal valid wiki governing src/auth.py, all committed clean."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "auth.py").write_text("def login() -> bool:\n    return True\n", encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    today = date.today().isoformat()
    with project_context(repo, w_root):
        target = w_root / "features" / "auth.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "---\n"
            "type: feature\n"
            "summary: auth login governance\n"
            "status: shipped\n"
            "version: 0.1.0\n"
            "applies_to:\n"
            "  - src/auth.py\n"
            f"last_updated: {today}\n"
            "---\n\n"
            "# Auth\n\n"
            "## Overview\n\n"
            "Auth login implementation.\n\n"
            "[← Back to Index](../INDEX.md)\n",
            encoding="utf-8",
        )
        regenerate_index_navigation(w_root, rebuild=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "timeout fixture wiki")
    return w_root


def _pre_change_code_digest_oracle(repo: Path) -> str:
    """Independent recomputation of the pre-change hash-object code digest."""
    import hashlib

    out = _git(
        repo,
        "-c", "core.quotepath=false", "ls-files", "--cached", "--others", "--exclude-standard",
    ).stdout
    files: list[str] = []
    for f in out.splitlines():
        norm = f.strip().strip('"').strip("'").replace("\\", "/")
        if not norm or norm.startswith(".brain-79/") or norm.startswith(".git/"):
            continue
        if norm in (".brain-79", ".git"):
            continue
        files.append(norm)

    existing: list[str] = []
    tokens: list[tuple[str, str]] = []
    for f in sorted(set(files)):
        f_path = repo / f
        if f_path.is_symlink():
            tokens.append((f, f"symlink:{os.readlink(f_path)}"))
        elif not f_path.exists():
            tokens.append((f, "deleted"))
        elif f_path.is_dir():
            tokens.append((f, "submodule:unknown"))
        elif f_path.is_file():
            existing.append(f)

    entries: list[tuple[str, str]] = []
    if existing:
        proc = subprocess.run(
            ["git", "hash-object", "--stdin-paths"],
            cwd=repo,
            input="\n".join(existing) + "\n",
            check=True,
            capture_output=True,
            text=True,
        )
        hashes = [h.strip() for h in proc.stdout.splitlines() if h.strip()]
        assert len(hashes) == len(existing)
        entries.extend(zip(existing, hashes))
    entries.extend(tokens)
    hasher = hashlib.sha256()
    for f, h in sorted(entries, key=lambda x: x[0]):
        hasher.update(f"{f}:{h}\n".encode("utf-8"))
    return hasher.hexdigest()


def test_code_digest_parity_and_timeout_unverified(tmp_path: Path) -> None:
    """AC-10: incremental digest equals pre-change algorithm; git timeout -> unverified."""
    repo = tmp_path / "repo"
    _setup_repo(repo)
    (repo / "sub").mkdir(parents=True, exist_ok=True)
    (repo / "a.py").write_text("A = 1\n", encoding="utf-8")
    (repo / "sub" / "b.py").write_text("B = 1\n", encoding="utf-8")
    (repo / "c.py").write_text("C = 1\n", encoding="utf-8")
    os.symlink("a.py", repo / "link.py")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial")

    # Dirty, deleted, and untracked paths alongside clean + symlinked ones.
    (repo / "sub" / "b.py").write_text("B = 2\n", encoding="utf-8")
    os.remove(repo / "c.py")
    (repo / "d.py").write_text("D = 1\n", encoding="utf-8")

    assert compute_code_digest(repo) == _pre_change_code_digest_oracle(repo)

    # Timeout fixture: handoff recorded with the current digest, then the
    # stage-0/status git calls feeding the digest time out.
    w_root = repo / ".brain-79"
    (w_root / "handoffs").mkdir(parents=True, exist_ok=True)
    (w_root / "SCHEMA.md").write_text(
        "---\ntype: wiki-schema\nsummary: schema\nschema_version: 3\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    handoff_rel = write_handoff(
        session_type="feature",
        summary="Timeout classification fixture.",
        completed_work=["Setup"],
        pending_work=["Next step"],
        boot_instruction="Continue.",
        _has_session_writes=True,
        wiki_root=w_root,
    )
    handoff_path = w_root / handoff_rel
    timeout = GitTimeoutError("Git command timed out after 10.0s")
    with (
        patch("brain79.core.git_ops.git_ls_files_stage0", side_effect=timeout, create=True),
        patch("brain79.core.git_ops.git_dirty_paths", side_effect=timeout, create=True),
    ):
        freshness = compute_handoff_freshness(handoff_path, wiki_root=w_root)
    assert freshness.state == "unverified"
    assert freshness.code_changed is None
    assert any("code digest unavailable: timeout" in r for r in freshness.reasons)


def test_timeout_surfaces_lint_orient_and_index(tmp_path: Path) -> None:
    """AC-11: lint CRITICAL+timeout, orient 2.0s warnings, index degraded reason surfaced."""
    repo = tmp_path / "repo"
    w_root = build_timeout_wiki(repo)

    # Lint: forced TIMEOUT_SECONDS expiry -> timeout_reached + CRITICAL.
    with patch("brain79.core.lint.TIMEOUT_SECONDS", 0.0):
        lint_res = collect_wiki_lint_results(w_root)
    assert lint_res.timeout_reached is True
    assert lint_res.status == "CRITICAL"

    timeout = GitTimeoutError("Git command timed out after 2.0s")
    # Orient: git_dirty_paths timeout -> pinned warning line.
    with patch("brain79.core.git_ops.git_dirty_paths", side_effect=timeout):
        rendered = orient_session(wiki_root=w_root)
    assert "Warning: git dirty-path discovery timed out after 2.0s" in rendered
    assert "path signals may be incomplete" in rendered

    # Index: git_ls_files timeout inside build -> degraded attrs + FS fallback.
    with patch.object(drift_mod, "git_ls_files_with_stage0", side_effect=timeout):
        ws = WorkspaceIndex.build(repo, w_root)
    assert ws.git_ls_files_degraded is True
    assert ws.degraded_reason == "git ls-files timed out after 2.0s"
    assert "src/auth.py" in ws.all_paths

    # Orient surfaces the degraded reason.
    with patch.object(drift_mod, "git_ls_files_with_stage0", side_effect=timeout):
        rendered_index = orient_session(wiki_root=w_root)
    assert "git ls-files timed out after 2.0s" in rendered_index

    # ci-check surfaces it as the workspace_index_degraded warning issue.
    with patch.object(drift_mod, "git_ls_files_with_stage0", side_effect=timeout):
        report = run_ci_check(project_root=repo, wiki_root=w_root)
    degraded = [i for i in report.issues if i.get("rule") == "workspace_index_degraded"]
    assert degraded, report.issues
    assert degraded[0]["severity"] == "warning"
    assert "git ls-files timed out after 2.0s" in str(degraded[0]["message"])
    # F-1: the degraded warning drives the outcome — strict fails (exit 1),
    # balanced warns (exit 0) — and is counted in lint_warnings_count.
    assert report.exit_code == 1
    assert report.status == "failed"
    assert report.lint_warnings_count >= 1
    with patch.object(drift_mod, "git_ls_files_with_stage0", side_effect=timeout):
        balanced = run_ci_check(project_root=repo, wiki_root=w_root, enforcement="balanced")
    assert balanced.exit_code == 0
    assert balanced.status == "warning"


def test_module_caches_are_bounded_fifo(tmp_path: Path) -> None:
    """AC-12: _FILE_HASH_CACHE<=4096, _SCHEMA_CACHE<=128, GitSessionCache dicts<=4096, FIFO."""
    from brain79.core.locks import BoundedFifoDict

    drift_mod._FILE_HASH_CACHE.clear()
    for i in range(5000):
        drift_mod._FILE_HASH_CACHE[(f"f{i}.py", i, i)] = "sha256:0000000000000000"
    assert len(drift_mod._FILE_HASH_CACHE) <= 4096
    assert ("f0.py", 0, 0) not in drift_mod._FILE_HASH_CACHE
    assert ("f4999.py", 4999, 4999) in drift_mod._FILE_HASH_CACHE
    assert isinstance(drift_mod._FILE_HASH_CACHE, BoundedFifoDict)

    from typing import cast

    schema_cache_any = cast("dict[tuple[str, int], object]", frontmatter_mod._SCHEMA_CACHE)
    frontmatter_mod.clear_schema_cache()
    for i in range(200):
        schema_cache_any[(f"root{i}", i)] = None
    assert len(frontmatter_mod._SCHEMA_CACHE) <= 128
    assert ("root0", 0) not in frontmatter_mod._SCHEMA_CACHE
    assert ("root199", 199) in frontmatter_mod._SCHEMA_CACHE

    cache = GitSessionCache()
    for i in range(5000):
        cache.head_by_root[(tmp_path, f"ref{i}")] = "x"
        cache.last_commit_by_key[(tmp_path, f"p{i}", "%H")] = None
        cache.first_parent_log_by_key[(tmp_path, (f"p{i}",), 50)] = []
        cache.blob_by_key[(tmp_path, "HEAD", f"p{i}")] = None
        cache.is_git_repo_by_root[tmp_path / f"r{i}"] = True
    key_builders = {
        "head_by_root": lambda i: (tmp_path, f"ref{i}"),
        "last_commit_by_key": lambda i: (tmp_path, f"p{i}", "%H"),
        "first_parent_log_by_key": lambda i: (tmp_path, (f"p{i}",), 50),
        "blob_by_key": lambda i: (tmp_path, "HEAD", f"p{i}"),
        "is_git_repo_by_root": lambda i: tmp_path / f"r{i}",
    }
    for name, d in (
        ("head_by_root", cache.head_by_root),
        ("last_commit_by_key", cache.last_commit_by_key),
        ("first_parent_log_by_key", cache.first_parent_log_by_key),
        ("blob_by_key", cache.blob_by_key),
        ("is_git_repo_by_root", cache.is_git_repo_by_root),
    ):
        assert len(d) <= 4096, name
        assert key_builders[name](0) not in d, name
        assert key_builders[name](4999) in d, name

    # FIFO, not LRU: touching the oldest survivor does not protect it.
    fifo: BoundedFifoDict[str, int] = BoundedFifoDict(3)
    fifo["a"] = 1
    fifo["b"] = 2
    fifo["c"] = 3
    fifo["a"] = 10  # re-insert oldest: position unchanged under FIFO
    fifo["d"] = 4
    assert "a" not in fifo
    assert list(fifo.keys()) == ["b", "c", "d"]


def _handoff_fixture(repo: Path) -> tuple[Path, Path]:
    _setup_repo(repo)
    (repo / "a.py").write_text("A = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial")
    w_root = repo / ".brain-79"
    (w_root / "handoffs").mkdir(parents=True, exist_ok=True)
    (w_root / "SCHEMA.md").write_text(
        "---\ntype: wiki-schema\nsummary: schema\nschema_version: 3\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    handoff_rel = write_handoff(
        session_type="feature",
        summary="Branch timeout fixture.",
        completed_work=["Setup"],
        pending_work=["Next step"],
        boot_instruction="Continue.",
        _has_session_writes=True,
        wiki_root=w_root,
    )
    return w_root, w_root / handoff_rel


def test_freshness_timeout_independent_git_branches(tmp_path: Path) -> None:
    """F-7: each git call feeding the code digest times out independently."""
    from brain79.core.handoff_freshness import _compute_code_digest_detailed

    repo = tmp_path / "repo"
    w_root, handoff_path = _handoff_fixture(repo)
    timeout = GitTimeoutError("Git command timed out after 10.0s")

    # Enumeration (single ls-files -s) timeout, via the freshness surface.
    with patch("brain79.core.handoff_freshness._run_git", side_effect=timeout):
        freshness = compute_handoff_freshness(handoff_path, wiki_root=w_root)
    assert freshness.state == "unverified"
    assert freshness.code_changed is None
    assert any("code digest unavailable: timeout" in r for r in freshness.reasons)

    # Status (dirty discovery) timeout only.
    with patch("brain79.core.git_ops.git_dirty_paths", side_effect=timeout):
        freshness = compute_handoff_freshness(handoff_path, wiki_root=w_root)
    assert freshness.state == "unverified"
    assert freshness.code_changed is None
    assert any("code digest unavailable: timeout" in r for r in freshness.reasons)

    # Stage-0 timeout only (provided file list, no preset, no enumeration).
    with patch("brain79.core.git_ops.git_ls_files_stage0", side_effect=timeout):
        digest, timed_out = _compute_code_digest_detailed(repo, workspace_files=["a.py"])
    assert digest == "unknown"
    assert timed_out is True


def test_freshness_timeout_precedence_over_foreign_and_stale(tmp_path: Path) -> None:
    """F-7: timeout classification wins over foreign_branch and stale (R-4.2)."""
    repo = tmp_path / "repo"
    w_root, handoff_path = _handoff_fixture(repo)
    timeout = GitTimeoutError("Git command timed out after 10.0s")

    # Foreign branch: handoff recorded on main, repo now on another branch.
    _git(repo, "branch", "-m", "other-branch")
    with patch("brain79.core.git_ops.git_dirty_paths", side_effect=timeout):
        freshness = compute_handoff_freshness(handoff_path, wiki_root=w_root)
    assert freshness.state == "unverified"
    assert freshness.code_changed is None
    assert any("code digest unavailable: timeout" in r for r in freshness.reasons)
    _git(repo, "branch", "-m", "main")

    # Stale wiki: article added after the handoff, digest git call times out.
    (w_root / "topics").mkdir(parents=True, exist_ok=True)
    (w_root / "topics" / "new.md").write_text("# New\n\nChanged after handoff.\n", encoding="utf-8")
    with patch("brain79.core.git_ops.git_dirty_paths", side_effect=timeout):
        freshness = compute_handoff_freshness(handoff_path, wiki_root=w_root)
    assert freshness.state == "unverified"
    assert freshness.code_changed is None
    assert any("code digest unavailable: timeout" in r for r in freshness.reasons)


def test_orient_with_handoff_uses_single_ls_files_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-3: orient with a real handoff issues at most 1 git ls-files call total."""
    import subprocess as subprocess_mod
    from typing import Any as _Any

    repo = tmp_path / "repo"
    w_root = build_timeout_wiki(repo)
    write_handoff(
        session_type="feature",
        summary="Orient ls-files count fixture.",
        completed_work=["Setup"],
        pending_work=["Next step"],
        boot_instruction="Continue.",
        _has_session_writes=True,
        wiki_root=w_root,
    )

    ls_files_calls = 0
    orig_run = subprocess_mod.run

    def spy_run(*args: _Any, **kwargs: _Any) -> _Any:
        nonlocal ls_files_calls
        cmd = args[0] if args else kwargs.get("args", [])
        cmd_str = " ".join(cmd) if isinstance(cmd, list) else str(cmd)
        if "ls-files" in cmd_str:
            ls_files_calls += 1
        return orig_run(*args, **kwargs)

    monkeypatch.setattr(subprocess_mod, "run", spy_run)
    rendered = orient_session(wiki_root=w_root)
    assert "Brain-79" in rendered
    assert ls_files_calls <= 1, f"Expected at most 1 git ls-files call in orient(), got {ls_files_calls}"
