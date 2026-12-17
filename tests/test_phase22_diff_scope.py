"""Phase 22 S2 tests: diff-scoped ci-check drift (AC-3, AC-4)."""

from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any
from unittest.mock import patch

from brain79.config import project_context
from brain79.core.ci_check import run_ci_check
from brain79.core.drift import compute_applies_to_manifest, detect_all_drift as _real_detect_all_drift
from brain79.core.init_project import init_project
from brain79.core.navigation import regenerate_index_navigation
from conftest import strip_seeded_foundational_articles


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _article(
    *,
    doc_type: str,
    summary: str,
    applies_to: str,
    digest: str | None,
    heading: str,
    extra_meta: str = "",
) -> str:
    return (
        "---\n"
        f"type: {doc_type}\n"
        f"summary: {summary}\n"
        "status: shipped\n"
        "version: 0.1.0\n"
        "applies_to:\n"
        f"  - {applies_to}\n"
        f"applies_to_digest: {digest}\n"
        f"{extra_meta}"
        "last_updated: 2026-11-24\n"
        "---\n\n"
        f"# {heading}\n\n"
        "## Overview\n\n"
        "Governing article body.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _build_repo(repo: Path) -> Path:
    """Wiki: A->src/auth.py, U->A, UU->U, B->src/other.py (drift committed on main), C inactive->auth."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "auth.py").write_text("def login() -> bool:\n    return True\n", encoding="utf-8")
    (repo / "src" / "other.py").write_text("def other() -> int:\n    return 1\n", encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    with project_context(repo, w_root):
        digest_auth, _, _ = compute_applies_to_manifest(["src/auth.py"], repo, w_root)
        digest_other, _, _ = compute_applies_to_manifest(["src/other.py"], repo, w_root)
        (w_root / "features").mkdir(parents=True, exist_ok=True)
        (w_root / "features" / "a.md").write_text(
            _article(
                doc_type="feature",
                summary="auth module behavior",
                applies_to="src/auth.py",
                digest=digest_auth,
                heading="Feature — Auth",
            ),
            encoding="utf-8",
        )
        (w_root / "features" / "b.md").write_text(
            _article(
                doc_type="feature",
                summary="other module behavior",
                applies_to="src/other.py",
                digest=digest_other,
                heading="Feature — Other",
            ),
            encoding="utf-8",
        )
        (w_root / "features" / "c.md").write_text(
            (
                "---\n"
                "type: feature\n"
                "summary: retired auth governance\n"
                "status: deprecated\n"
                "version: 0.1.0\n"
                "applies_to:\n"
                "  - src/auth.py\n"
                f"applies_to_digest: {digest_auth}\n"
                "last_updated: 2026-11-24\n"
                "---\n\n"
                "# Feature — Retired auth\n\n"
                "## Overview\n\n"
                "Retired.\n\n"
                "[← Back to Index](../INDEX.md)\n"
            ),
            encoding="utf-8",
        )
        digest_u, _, _ = compute_applies_to_manifest([".brain-79/features/a.md"], repo, w_root)
        (w_root / "features" / "umbrella.md").write_text(
            _article(
                doc_type="feature",
                summary="umbrella governing auth article",
                applies_to='".brain-79/features/a.md"',
                digest=digest_u,
                heading="Feature — Umbrella",
            ),
            encoding="utf-8",
        )
        digest_uu, _, _ = compute_applies_to_manifest([".brain-79/features/umbrella.md"], repo, w_root)
        (w_root / "features" / "uu.md").write_text(
            _article(
                doc_type="feature",
                summary="top umbrella governing umbrella article",
                applies_to='".brain-79/features/umbrella.md"',
                digest=digest_uu,
                heading="Feature — Top umbrella",
            ),
            encoding="utf-8",
        )
        regenerate_index_navigation(w_root, rebuild=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial governed repo")
    # Pre-existing drift for B, committed on main so it is outside any later branch diff.
    (repo / "src" / "other.py").write_text("def other() -> int:\n    return 2\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "change other without wiki update")
    return w_root


def _run_counted(repo: Path, **kwargs: Any) -> tuple[Any, list[dict[str, Any]]]:
    calls: list[dict[str, Any]] = []

    def counting(*args: Any, **kw: Any) -> Any:
        calls.append(dict(kw))
        return _real_detect_all_drift(*args, **kw)

    with patch("brain79.core.ci_check.detect_all_drift", side_effect=counting):
        # Also count calls routed through the drift module namespace would
        # double-count the lint documentation-drift check; the ci_check
        # namespace is the drift step under test (spec R-2.1).
        report = run_ci_check(project_root=repo, **kwargs)
    return report, calls


def test_ci_check_scopes_drift_to_diff_and_ripple_fixpoint(tmp_path: Path) -> None:
    """AC-3: one scoped drift evaluation over diff + ripple fixpoint; unrelated B ignored."""
    repo = tmp_path / "repo"
    _build_repo(repo)
    _git(repo, "checkout", "-b", "feat/auth-change")
    (repo / "src" / "auth.py").write_text("def login() -> bool:\n    return False\n", encoding="utf-8")
    _git(repo, "add", "src/auth.py")
    _git(repo, "commit", "-m", "modify auth without updating wiki")

    report, calls = _run_counted(repo, base_ref="main", head_ref="HEAD")
    assert report.changed_files == ["src/auth.py"]
    assert len(calls) == 1
    only = calls[0].get("only_articles")
    assert only is not None
    assert {"features/a.md", "features/umbrella.md", "features/uu.md"} <= set(only)
    assert "features/b.md" not in only
    assert "features/c.md" not in only
    drifted_paths = [item["article_path"] for item in report.drifted_articles]
    assert "features/a.md" in drifted_paths
    assert "features/b.md" not in drifted_paths

    # Second fixture (R-2.5): a changed wiki article enters the scope itself.
    repo2 = tmp_path / "repo2"
    _build_repo(repo2)
    _git(repo2, "checkout", "-b", "feat/wiki-change")
    a_path = repo2 / ".brain-79" / "features" / "a.md"
    a_path.write_text(a_path.read_text(encoding="utf-8") + "\nExtra governed sentence.\n", encoding="utf-8")
    _git(repo2, "add", "-A")
    _git(repo2, "commit", "-m", "touch wiki article only")

    report2, calls2 = _run_counted(repo2, base_ref="main", head_ref="HEAD")
    assert len(calls2) == 1
    only2 = calls2[0].get("only_articles")
    assert only2 is not None
    assert "features/a.md" in only2
    assert "features/umbrella.md" in only2
    assert "features/uu.md" in only2
    assert "features/b.md" not in only2

    # Third fixture: uncommitted repo where git status collapses untracked
    # directories (.brain-79/, src/); directory entries expand to their files.
    repo3 = tmp_path / "repo3"
    repo3.mkdir(parents=True, exist_ok=True)
    _git(repo3, "init", "-b", "main")
    _git(repo3, "config", "user.email", "test@example.com")
    _git(repo3, "config", "user.name", "Test User")
    (repo3 / "src").mkdir(parents=True, exist_ok=True)
    (repo3 / "src" / "auth.py").write_text("def login() -> bool:\n    return True\n", encoding="utf-8")
    (repo3 / "src" / "other.py").write_text("def other() -> int:\n    return 1\n", encoding="utf-8")
    init_project(repo3, install_git_hooks_flag=False)
    w3 = repo3 / ".brain-79"
    strip_seeded_foundational_articles(w3)
    with project_context(repo3, w3):
        d_auth, _, _ = compute_applies_to_manifest(["src/auth.py"], repo3, w3)
        d_other, _, _ = compute_applies_to_manifest(["src/other.py"], repo3, w3)
        (w3 / "features" / "a.md").write_text(
            _article(
                doc_type="feature",
                summary="auth module behavior",
                applies_to="src/auth.py",
                digest=d_auth,
                heading="Feature — Auth",
            ),
            encoding="utf-8",
        )
        (w3 / "features" / "b.md").write_text(
            _article(
                doc_type="feature",
                summary="other module behavior",
                applies_to="src/other.py",
                digest=d_other,
                heading="Feature — Other",
            ),
            encoding="utf-8",
        )
        regenerate_index_navigation(w3, rebuild=True)
    (repo3 / "src" / "other.py").write_text("def other() -> int:\n    return 2\n", encoding="utf-8")

    report3, calls3 = _run_counted(repo3)
    assert len(calls3) == 1
    only3 = calls3[0].get("only_articles")
    assert only3 is not None
    assert {"features/a.md", "features/b.md"} <= set(only3)
    drifted3 = [item["article_path"] for item in report3.drifted_articles]
    assert "features/b.md" in drifted3

    # Fourth fixture (rename): renaming a governed file must seed the scope
    # with the rename origin so missing-file drift is not silently suppressed,
    # while report surfacing keeps the destination-only changed list.
    repo4 = tmp_path / "repo4"
    _build_repo(repo4)
    _git(repo4, "checkout", "-b", "feat/rename-auth")
    _git(repo4, "mv", "src/auth.py", "src/auth_renamed.py")
    _git(repo4, "commit", "-m", "rename governed auth module")

    report4, calls4 = _run_counted(repo4, base_ref="main", head_ref="HEAD")
    assert report4.changed_files == ["src/auth_renamed.py"]
    assert len(calls4) == 1
    only4 = calls4[0].get("only_articles")
    assert only4 is not None
    assert "features/a.md" in only4
    drifted4 = [item["article_path"] for item in report4.drifted_articles]
    assert "features/a.md" in drifted4

    # Fifth fixture (F-4): committed wiki with only an untracked workspace
    # directory governed by an article; directory expansion alone must seed it.
    repo5 = tmp_path / "repo5"
    repo5.mkdir(parents=True, exist_ok=True)
    _git(repo5, "init", "-b", "main")
    _git(repo5, "config", "user.email", "test@example.com")
    _git(repo5, "config", "user.name", "Test User")
    (repo5 / "src").mkdir(parents=True, exist_ok=True)
    (repo5 / "src" / "auth.py").write_text("def login() -> bool:\n    return True\n", encoding="utf-8")
    (repo5 / "pkg").mkdir(parents=True, exist_ok=True)
    (repo5 / "pkg" / "x.py").write_text("def x() -> int:\n    return 1\n", encoding="utf-8")
    init_project(repo5, install_git_hooks_flag=False)
    w5 = repo5 / ".brain-79"
    strip_seeded_foundational_articles(w5)
    with project_context(repo5, w5):
        d_pkg, _, _ = compute_applies_to_manifest(["pkg/*.py"], repo5, w5)
        (w5 / "features" / "d.md").write_text(
            _article(
                doc_type="feature",
                summary="pkg module behavior",
                applies_to="pkg/*.py",
                digest=d_pkg,
                heading="Feature — Pkg",
            ),
            encoding="utf-8",
        )
        regenerate_index_navigation(w5, rebuild=True)
    _git(repo5, "add", ".brain-79", "src")
    _git(repo5, "commit", "-m", "committed wiki governing untracked pkg")

    report5, calls5 = _run_counted(repo5)
    assert len(calls5) == 1
    only5 = calls5[0].get("only_articles")
    assert only5 is not None
    assert "features/d.md" in only5

    # Sixth fixture (F-5 delete): deleting a governed wiki article keeps the
    # raw seed as a ripple root so umbrella + uu enter the scope and the
    # missing-file drift is reported; the deleted article itself is not scoped.
    repo6 = tmp_path / "repo6"
    _build_repo(repo6)
    _git(repo6, "checkout", "-b", "feat/delete-article")
    _git(repo6, "rm", "-q", ".brain-79/features/a.md")
    _git(repo6, "commit", "-m", "delete governed auth article")

    report6, calls6 = _run_counted(repo6, base_ref="main", head_ref="HEAD")
    assert report6.changed_files == [".brain-79/features/a.md"]
    assert len(calls6) == 1
    only6 = calls6[0].get("only_articles")
    assert only6 is not None
    assert "features/a.md" not in only6
    assert {"features/umbrella.md", "features/uu.md"} <= set(only6)
    drifted6 = [item["article_path"] for item in report6.drifted_articles]
    assert "features/umbrella.md" in drifted6

    # Seventh fixture (F-5 rename): destination scoped, umbrella + uu enter
    # via the rename-origin seed, and missing-file drift is reported.
    repo7 = tmp_path / "repo7"
    _build_repo(repo7)
    _git(repo7, "checkout", "-b", "feat/rename-article")
    _git(repo7, "mv", ".brain-79/features/a.md", ".brain-79/features/a2.md")
    _git(repo7, "commit", "-m", "rename governed auth article")

    report7, calls7 = _run_counted(repo7, base_ref="main", head_ref="HEAD")
    assert report7.changed_files == [".brain-79/features/a2.md"]
    assert len(calls7) == 1
    only7 = calls7[0].get("only_articles")
    assert only7 is not None
    assert "features/a.md" not in only7
    assert {"features/a2.md", "features/umbrella.md", "features/uu.md"} <= set(only7)
    drifted7 = [item["article_path"] for item in report7.drifted_articles]
    assert "features/umbrella.md" in drifted7


def test_ci_check_full_corpus_fallback_without_diff(tmp_path: Path, monkeypatch: Any) -> None:
    """AC-4: unresolvable diff falls back to full-corpus drift (only_articles=None)."""
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    repo = tmp_path / "repo"
    _build_repo(repo)
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""

    report, calls = _run_counted(repo)
    assert report.changed_files == []
    assert len(calls) == 1
    assert calls[0].get("only_articles") is None
    drifted_paths = [item["article_path"] for item in report.drifted_articles]
    assert "features/b.md" in drifted_paths
