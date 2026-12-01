"""Offline unit tests for SPEC-018 Capability 5 (Concurrent PR & merge-queue simulator)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from benchmarks.scale.concurrency import (
    ConcurrencyResult,
    detect_drift_lock_anomalies,
    simulate_concurrent_prs,
)
from benchmarks.scale.models import GeneratedWorkload


class TestDriftLockAnomalyDetection:
    """Unit tests for sentinel, silent base-reversion, and unpruned-deletion detection."""

    def test_detects_sentinel_base_reversion_and_unpruned_key(self) -> None:
        base = {
            "version": 1,
            "articles": {
                "features/a.md": {"aggregate_digest": "aaa", "files": {"a.py": "111"}},
                "features/b.md": {"aggregate_digest": "bbb", "files": {"b.py": "222"}},
                "features/del.md": {"aggregate_digest": "ddd", "files": {"d.py": "444"}},
            },
        }
        ours = {
            "version": 1,
            "articles": {
                "features/a.md": {"aggregate_digest": "aaa_ours", "files": {"a.py": "111_o"}},
                "features/b.md": {"aggregate_digest": "bbb", "files": {"b.py": "222"}},
                # features/del.md was deleted on ours
            },
        }
        theirs = {
            "version": 1,
            "articles": {
                "features/a.md": {"aggregate_digest": "aaa", "files": {"a.py": "111"}},
                "features/b.md": {"aggregate_digest": "bbb_theirs", "files": {"b.py": "222_t"}},
                "features/del.md": {"aggregate_digest": "ddd", "files": {"d.py": "444"}},
            },
        }
        # Merged reverted b.md to base ("bbb"), kept deleted key, and has a sentinel
        merged = {
            "version": 1,
            "articles": {
                "features/a.md": {"aggregate_digest": "aaa_ours", "files": {"a.py": "111_o"}},
                "features/b.md": {"aggregate_digest": "bbb", "files": {"b.py": "222"}},
                "features/del.md": {"aggregate_digest": "ddd", "files": {"d.py": "444"}},
                "features/c.md": {"aggregate_digest": "__CONFLICT__", "files": {}},
            },
        }
        anomalies = detect_drift_lock_anomalies(
            base_lock=base,
            ours_lock=ours,
            theirs_lock=theirs,
            merged_lock=merged,
            deleted_articles={"features/del.md"},
        )
        assert anomalies.conflict_sentinels >= 1
        assert anomalies.silent_base_reversions >= 1
        assert anomalies.unpruned_deleted_keys >= 1


class TestConcurrentPrSimulator:
    """AC-8: Concurrent PR simulation across squash, rebase, and no-ff modes."""

    def test_xs_all_three_modes_isolated_and_deterministic(
        self, xs_workload: GeneratedWorkload
    ) -> None:
        head_before = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=xs_workload.repo_dir, text=True
        ).strip()

        for mode in ("squash", "rebase", "no-ff"):
            res = simulate_concurrent_prs(
                workload=xs_workload,
                k_prs=1,
                zipf_skew=0.0,
                mode=mode,
                seed=42,
            )
            assert isinstance(res, ConcurrencyResult)
            assert res.mode == mode
            assert res.total_prs == 1
            assert 0.0 <= res.conflict_rate <= 1.0
            assert res.sustainable_throughput_pr_per_h >= 0.0
            assert res.p95_service_latency_s >= 0.0

        # Determinism check for same seed
        res_a = simulate_concurrent_prs(
            workload=xs_workload, k_prs=1, zipf_skew=1.1, mode="squash", seed=99
        )
        res_b = simulate_concurrent_prs(
            workload=xs_workload, k_prs=1, zipf_skew=1.1, mode="squash", seed=99
        )
        assert res_a.conflicts_by_file == res_b.conflicts_by_file
        assert res_a.clean_merges == res_b.clean_merges

        # Base repo must remain untouched
        head_after = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=xs_workload.repo_dir, text=True
        ).strip()
        assert head_before == head_after

    def test_forced_conflicts_deletion_verify_and_repairs(
        self, xs_workload: GeneratedWorkload
    ) -> None:
        res = simulate_concurrent_prs(
            workload=xs_workload,
            k_prs=6,
            zipf_skew=1.1,
            mode="squash",
            seed=42,
            force_scenarios=True,
        )
        assert res.total_prs == 6
        assert set(res.conflicts_by_file.keys()) == {
            "source",
            "markdown",
            "INDEX.md",
            "drift.lock",
        }
        assert res.conflicts_by_file["source"] >= 1
        assert res.conflicts_by_file["markdown"] >= 1
        assert res.redo_count >= 2
        assert res.final_main_lint_ok is True
        assert res.silent_drift_articles == 0
        assert res.sustainable_throughput_pr_per_h > 0.0

    def test_uniform_squash_no_cascading_re_verification(
        self, xs_workload: GeneratedWorkload
    ) -> None:
        res = simulate_concurrent_prs(
            workload=xs_workload,
            k_prs=6,
            zipf_skew=0.0,
            mode="squash",
            seed=42,
        )
        assert res.total_prs == 6
        assert res.final_main_ci_ok is True
        re_verified_share = res.re_verification_count / res.total_prs
        assert re_verified_share < 0.5, f"Cascading ci-check failure: {res}"
