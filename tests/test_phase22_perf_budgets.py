"""Phase 22 S5 tests: budget gating scope, benchmark warm-up, tracked-tree cleanliness."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from brain79.config import project_context
from brain79.core.init_project import init_project
from brain79.core.navigation import regenerate_index_navigation
from brain79.core.session_commit import commit_session
from benchmarks.scale.evaluator import SCHEMA_VERSION, evaluate_results
from conftest import strip_seeded_foundational_articles

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_scale_benchmark.py"


def _load_runner_module() -> Any:
    spec = importlib.util.spec_from_file_location("run_scale_benchmark_s5", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    )


def _porcelain_tracked(repo: Path) -> str:
    out = _git(repo, "status", "--porcelain", "--untracked-files=no").stdout
    return out.strip()


def _passing_tier(tier: str) -> dict[str, Any]:
    """Minimal tier payload passing every R-6.1..R-6.11 budget; no concurrency block."""
    if tier == "M":
        orient, lint, ci, rss, soak, distractor = 1.0, 8.0, 10.0, 100_000_000, 8_000_000, 0.80
    else:
        orient, lint, ci, rss, soak, distractor = 2.0, 30.0, 15.0, 200_000_000, 16_000_000, 0.70
    return {
        "articles": 120 if tier == "M" else 500,
        "source_files": 10_000 if tier == "M" else 50_000,
        "hotpath": {
            "orient_task": {"p95_s": orient, "p50_s": orient / 2, "unstable": False,
                            "peak_rss_bytes": rss, "status": "ok", "degradations": []},
            "lint_strict": {"p95_s": lint, "p50_s": lint / 2, "unstable": False,
                            "peak_rss_bytes": rss, "status": "ok", "degradations": []},
            "ci_check_10": {"p95_s": ci, "p50_s": ci / 2, "unstable": False,
                            "peak_rss_bytes": rss, "status": "ok", "degradations": []},
        },
        "soak": {"rss_growth_bytes": soak},
        "retrieval": {
            "explicit-paths": {"recall_at_4": 1.0},
            "distractor-heavy": {"recall_at_4": distractor},
        },
        "lint_clean": True,
    }


def _results(**tier_overrides: Any) -> dict[str, Any]:
    tiers = {"M": _passing_tier("M"), "L": _passing_tier("L")}
    for name, patch in tier_overrides.items():
        tiers[name] = {**tiers[name], **patch}
    return {"schema_version": SCHEMA_VERSION, "tiers": tiers}


def test_phase22_gating_scopes_eleven_budgets_and_non_gating_concurrency() -> None:
    """AC-16/17/18 evaluator core: only R-6.1..R-6.11 gate; concurrency never blocks."""
    evaluation = evaluate_results(_results(), phase22_budget_gating=True)

    gating = evaluation["phase22_gating"]
    assert gating["passed"] is True, gating["budgets"]
    assert len(gating["budgets"]) == 16  # 11 requirement numbers, tier-expanded
    assert {b["r_id"] for b in gating["budgets"]} == {f"R-6.{i}" for i in range(1, 12)}
    for tier in ("M", "L"):
        for metric in (
            "throughput_pr_per_h",
            "unresolved_index_or_lock_conflicts",
            "silent_drift_articles",
            "re_verified_share",
        ):
            verdict = evaluation["verdicts"][tier][metric]
            assert verdict["status"] == "NON_GATING", (tier, metric, verdict)
    assert all(
        w["metric"] not in {
            "throughput_pr_per_h",
            "unresolved_index_or_lock_conflicts",
            "silent_drift_articles",
            "re_verified_share",
        }
        for w in evaluation["wall_map"]
    )


def test_phase22_gating_missing_and_breach_fail_closed() -> None:
    """AC-16/17/18 evaluator core: a missing budget or a breach flips the gate closed."""
    missing = evaluate_results(
        _results(L={"soak": {}}), phase22_budget_gating=True
    )
    assert missing["phase22_gating"]["passed"] is False
    soak_L = [b for b in missing["phase22_gating"]["budgets"] if b["r_id"] == "R-6.8"]
    assert soak_L and soak_L[0]["status"] == "MISSING", soak_L

    breached = _results()
    breached["tiers"]["M"]["retrieval"]["distractor-heavy"] = {"recall_at_4": 0.69}
    evaluation = evaluate_results(breached, phase22_budget_gating=True)
    assert evaluation["phase22_gating"]["passed"] is False
    distractor_M = [
        b for b in evaluation["phase22_gating"]["budgets"] if b["r_id"] == "R-6.10" and b["tier"] == "M"
    ]
    assert distractor_M and distractor_M[0]["status"] == "BREACH", distractor_M


def test_benchmark_warmup_populates_both_caches(tmp_path: Path) -> None:
    """Benchmark warm-up (Q-2): one persisting session-commit populates both caches."""
    from benchmarks.scale.generator import generate_workload

    runner = _load_runner_module()
    workload = generate_workload(
        tier="XS", seed=42, fixed_date="2026-01-15", out_dir=tmp_path / "ws"
    )
    try:
        cache_dir = workload.repo_dir / ".brain-79" / ".cache"
        for name in ("content-hashes.json", "fts5.sqlite3"):
            (cache_dir / name).unlink(missing_ok=True)
        runner._warm_up_workload(workload, timeout_s=120.0)
        assert (cache_dir / "content-hashes.json").is_file()
        assert (cache_dir / "fts5.sqlite3").is_file()
        data = json.loads((cache_dir / "content-hashes.json").read_text(encoding="utf-8"))
        assert data["version"] == 1 and data["entries"], data
    finally:
        workload.cleanup()


AUTH_V1 = "def login() -> bool:\n    return True\n"


def _auth_article() -> str:
    return (
        "---\n"
        "type: feature\n"
        "summary: auth login governance\n"
        "status: shipped\n"
        "version: 0.1.0\n"
        "applies_to:\n"
        "  - src/auth.py\n"
        "last_updated: 2026-12-16\n"
        "---\n\n"
        "# Auth\n\n"
        "## Overview\n\n"
        "Auth login implementation.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _handoff(summary: str) -> dict[str, Any]:
    return {
        "session_type": "feature",
        "summary": summary,
        "completed_work": ["cache fixture setup"],
        "pending_work": ["next cache step"],
        "boot_instruction": "continue cache fixture",
    }


def test_cache_operations_leave_tracked_tree_clean(tmp_path: Path) -> None:
    """AC-19 / R-6.12: cache create/delete/refresh never touches the tracked tree."""
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir()
    (repo / "src" / "auth.py").write_text(AUTH_V1, encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    with project_context(repo, w_root):
        target = w_root / "features" / "auth.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_auth_article(), encoding="utf-8")
        regenerate_index_navigation(w_root, rebuild=True)
        seeded = commit_session(
            writes=[{"path": "features/auth.md", "content": _auth_article()}],
            wiki_root=w_root,
        )
    assert seeded["success"] is True
    assert (w_root / "drift.lock").is_file()
    exclude = repo / ".git" / "info" / "exclude"
    exclude.write_text(exclude.read_text(encoding="utf-8") + ".brain-79/.cache/\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "phase22 s5 clean-tree fixture")
    exclude.write_text(
        exclude.read_text(encoding="utf-8").replace(".brain-79/.cache/\n", ""),
        encoding="utf-8",
    )

    assert _porcelain_tracked(repo) == ""
    drift_lock_before = (w_root / "drift.lock").read_bytes()
    gitignore_before = (w_root / ".gitignore").read_bytes()
    cache_dir = w_root / ".cache"
    oid_cache = cache_dir / "content-hashes.json"
    fts_db = cache_dir / "fts5.sqlite3"

    def assert_clean_throughout() -> None:
        assert _porcelain_tracked(repo) == "", _porcelain_tracked(repo)
        assert (w_root / "drift.lock").read_bytes() == drift_lock_before
        assert (w_root / ".gitignore").read_bytes() == gitignore_before

    with project_context(repo, w_root):
        # SPEC-202612 S1/C-2: summary-only commit drives cache population.
        result = commit_session({"session_summary": "populate caches"}, wiki_root=w_root)
    assert result["success"] is True
    assert oid_cache.is_file() and fts_db.is_file()
    assert_clean_throughout()
    untracked = _git(repo, "status", "--porcelain", "--untracked-files=all").stdout
    assert ".brain-79/.cache/content-hashes.json" not in untracked, untracked
    assert ".brain-79/.cache/fts5.sqlite3" not in untracked, untracked

    oid_cache.unlink()
    fts_db.unlink()
    assert_clean_throughout()

    with project_context(repo, w_root):
        result = commit_session({"session_summary": "repopulate caches"}, wiki_root=w_root)
    assert result["success"] is True
    assert oid_cache.is_file() and fts_db.is_file()
    assert_clean_throughout()


def _run_evaluate_cli(tmp_path: Path, label: str, payload: dict[str, Any]) -> int:
    runner = _load_runner_module()
    out_dir = tmp_path / label
    out_dir.mkdir(parents=True)
    (out_dir / "results.json").write_text(json.dumps(payload), encoding="utf-8")
    return int(runner.main([
        "--mode", "evaluate",
        "--tiers", "M,L",
        "--out", str(out_dir),
        "--fail-on-breach",
    ]))


def test_evaluate_cli_all_pass_exits_zero(tmp_path: Path) -> None:
    """F-4 runner contract: fabricated all-pass M/L results exit 0 under --fail-on-breach."""
    assert _run_evaluate_cli(tmp_path, "allpass", _results()) == 0


def test_evaluate_cli_breach_exits_one(tmp_path: Path) -> None:
    """F-4 runner contract: one breached R-6.x budget exits 1 under --fail-on-breach."""
    breached = _results()
    breached["tiers"]["M"]["retrieval"]["distractor-heavy"] = {"recall_at_4": 0.69}
    assert _run_evaluate_cli(tmp_path, "breach", breached) == 1


def test_evaluate_cli_missing_tier_exits_one(tmp_path: Path) -> None:
    """F-4 runner contract: a wholly missing tier (every budget MISSING) exits 1."""
    payload = _results()
    del payload["tiers"]["L"]
    assert _run_evaluate_cli(tmp_path, "missing-tier", payload) == 1


def test_evaluate_cli_hotpath_timeout_exits_one(tmp_path: Path) -> None:
    """F-4 runner contract: an M/L hotpath timeout status exits 1 under --fail-on-breach."""
    payload = _results()
    payload["tiers"]["L"]["hotpath"]["orient_task"]["status"] = "timeout"
    assert _run_evaluate_cli(tmp_path, "timeout", payload) == 1


def test_warmup_failure_fails_closed_with_partial_results(tmp_path: Path, monkeypatch: Any) -> None:
    """F-4 warm-up contract: warm-up failure aborts measure with exit 1 and partial results."""
    runner = _load_runner_module()
    empty_repo = tmp_path / "empty-ws"
    empty_repo.mkdir()
    fake_workload = types.SimpleNamespace(repo_dir=empty_repo)
    with pytest.raises(RuntimeError):
        runner._warm_up_workload(fake_workload, timeout_s=30.0)

    monkeypatch.setattr(runner, "generate_workload", lambda **_kw: fake_workload)
    out_dir = tmp_path / "warmup-out"
    rc = runner.main([
        "--mode", "measure",
        "--tiers", "M,L",
        "--timeout-s", "30",
        "--out", str(out_dir),
        "--fail-on-breach",
    ])
    assert rc == 1
    partial = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
    assert partial["tiers"] == {}


def test_cache_operations_with_writes_leave_drift_lock_unchanged(tmp_path: Path) -> None:
    """AC-19 extension: a write-carrying commit leaves drift.lock bytes cache-independent."""
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir()
    (repo / "src" / "auth.py").write_text(AUTH_V1, encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    revised = _auth_article().replace(
        "Auth login implementation.", "Auth login implementation, revised."
    )
    with project_context(repo, w_root):
        target = w_root / "features" / "auth.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_auth_article(), encoding="utf-8")
        regenerate_index_navigation(w_root, rebuild=True)
        seeded = commit_session(
            writes=[{"path": "features/auth.md", "content": _auth_article()}],
            wiki_root=w_root,
        )
    assert seeded["success"] is True
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "phase22 s5c1 write-cache fixture")
    cache_dir = w_root / ".cache"
    oid_cache = cache_dir / "content-hashes.json"
    fts_db = cache_dir / "fts5.sqlite3"
    gitignore_before = (w_root / ".gitignore").read_bytes()

    with project_context(repo, w_root):
        first = commit_session(
            writes=[{"path": "features/auth.md", "content": revised}],
            wiki_root=w_root,
        )
    assert first["success"] is True
    assert oid_cache.is_file() and fts_db.is_file()
    drift_lock_with_caches = (w_root / "drift.lock").read_bytes()

    oid_cache.unlink()
    fts_db.unlink()
    with project_context(repo, w_root):
        second = commit_session(
            writes=[{"path": "features/auth.md", "content": revised}],
            wiki_root=w_root,
        )
    assert second["success"] is True
    assert oid_cache.is_file() and fts_db.is_file()
    assert (w_root / "drift.lock").read_bytes() == drift_lock_with_caches
    assert (w_root / ".gitignore").read_bytes() == gitignore_before
