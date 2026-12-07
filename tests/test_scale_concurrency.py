"""Offline unit tests for SPEC-018 Capability 5 (Concurrent PR & merge-queue simulator)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from benchmarks.scale.concurrency import (
    ConcurrencyResult,
    count_silent_drift_articles,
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

    def test_detects_real_v2_sentinel_and_targets_silent_drift(self, tmp_path: Path) -> None:
        from brain79.core.drift import compute_file_content_digest

        v2_sentinel_merged: dict[str, object] = {
            "version": "2.0",
            "articles": {
                "features/conflict.md": {
                    "conflict": True,
                    "count": 0,
                    "digest": "sha256:0000000000000000",
                    "targets": {},
                }
            },
        }
        anomalies = detect_drift_lock_anomalies(
            base_lock={"version": "2.0", "articles": {}},
            ours_lock={"version": "2.0", "articles": {}},
            theirs_lock={"version": "2.0", "articles": {}},
            merged_lock=v2_sentinel_merged,
            deleted_articles=set(),
        )
        assert anomalies.conflict_sentinels == 1

        # Silent drift over v2.0 targets (sha256:<16 hex>)
        src_file = tmp_path / "src" / "mod.py"
        src_file.parent.mkdir(parents=True)
        src_file.write_text("VALUE = 1\n", encoding="utf-8")
        digest_before = compute_file_content_digest(src_file)
        src_file.write_text("VALUE = 22222\n", encoding="utf-8")

        lock_data: dict[str, object] = {
            "version": "2.0",
            "articles": {
                "features/silent.md": {"targets": {"src/mod.py": digest_before}},
                "features/alerted.md": {"targets": {"src/mod.py": digest_before}},
            },
        }
        # alerted.md has an active drift alert; silent.md does not -> silent_drift == 1
        silent_count = count_silent_drift_articles(
            repo_dir=tmp_path,
            lock_data=lock_data,
            alerted_articles={"features/alerted.md"},
        )
        assert silent_count == 1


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

    def test_r5_1_section_index_conflict_classification_and_delete_skip(
        self, xs_workload: GeneratedWorkload
    ) -> None:
        from benchmarks.scale.concurrency import _apply_pr_intent, _classify_conflict_path

        assert _classify_conflict_path(".brain-79/INDEX.md") == "INDEX.md"
        assert _classify_conflict_path(".brain-79/features/INDEX.md") == "INDEX.md"
        assert _classify_conflict_path(".brain-79/features/INDEX-a.md") == "INDEX.md"
        assert _classify_conflict_path(".brain-79/features/auth.md") == "markdown"
        assert _classify_conflict_path(".brain-79/drift.lock") == "drift.lock"

        # Verify action="delete" skips section/shard index files before navigate --regenerate
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            work_repo = Path(tmp) / "repo"
            shutil.copytree(xs_workload.repo_dir, work_repo)
            art_rel = next(iter(xs_workload.ground_truth.articles))
            shard_file = work_repo / ".brain-79" / "features" / "INDEX-a.md"
            shard_file.write_text(
                f"---\ntype: navigation\nindex_kind: shard\nsection: features\nshard: \"a\"\nlast_updated: 2026-01-15\n---\n\n# Features index (shard a)\n\n## Quick navigation\n- [Art]({Path(art_rel).name}) — {art_rel}\n",
                encoding="utf-8",
            )
            deleted, ok = _apply_pr_intent(
                repo_dir=work_repo,
                pr_idx=99,
                action="delete",
                src_rel="src/pkg_0000/mod_0000.py",
                art_rel=art_rel,
                forced_conflict_tag=None,
            )
            assert ok is True
            assert art_rel in deleted
