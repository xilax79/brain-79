"""Offline unit tests for SPEC-018 Capabilities 2 & 3 (hot-path, soak, timeouts, footprint)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmarks.scale.footprint import (
    SilentDegradationDetector,
    collect_context_footprint,
    parse_orient_output,
)
from benchmarks.scale.generator import generate_workload
from benchmarks.scale.hotpath import (
    OperationStats,
    collect_host_fingerprint,
    compute_operation_stats,
    fit_log_log_exponent,
    measure_hotpath_suite,
    normalize_ru_maxrss_bytes,
)
from benchmarks.scale.soak import measure_mcp_soak


class TestHotpathAndRss:
    """AC-3, AC-4, AC-5: Hot-path latency, normalized RSS, rg variants, dispersion, scaling."""

    def test_ru_maxrss_normalization_and_missing_resource(self) -> None:
        # macOS Darwin returns bytes; Linux returns KiB
        assert normalize_ru_maxrss_bytes(10_485_760, system="Darwin") == 10_485_760
        assert normalize_ru_maxrss_bytes(10_240, system="Linux") == 10_485_760
        assert normalize_ru_maxrss_bytes(None, system="Linux") is None

    def test_dispersion_unstable_flag_and_log_log_fit(self) -> None:
        stable = compute_operation_stats(
            name="stable_op",
            samples_s=[1.00, 1.02, 0.99, 1.01, 1.00],
            peak_rss_bytes=20_000_000,
        )
        assert isinstance(stable, OperationStats)
        assert stable.unstable is False
        assert stable.min_s <= stable.p50_s <= stable.p95_s <= stable.p99_s <= stable.max_s

        unstable = compute_operation_stats(
            name="noisy_op",
            samples_s=[0.5, 0.6, 1.0, 2.0, 2.5],
            peak_rss_bytes=20_000_000,
        )
        assert unstable.iqr_over_median > 0.30
        assert unstable.unstable is True

        # Synthetic y = 2.0 * x^1.5 -> exponent should match within +/-0.05
        xs = [50.0, 200.0, 500.0, 2000.0]
        ys = [2.0 * (x**1.5) for x in xs]
        slope = fit_log_log_exponent(xs, ys)
        assert abs(slope - 1.5) <= 0.05

    def test_xs_hotpath_suite_rss_and_timeout(self, tmp_path: Path) -> None:
        workload = generate_workload(tier="XS", seed=42, out_dir=tmp_path / "xs")
        fingerprint = collect_host_fingerprint()
        assert fingerprint.os_name
        assert fingerprint.cpu_count >= 1
        assert fingerprint.python_version

        # Measure subset or full suite with repeat=2 for fast offline unit test
        results = measure_hotpath_suite(
            workload=workload,
            repeat=2,
            timeout_s=60.0,
            operations=("orient_task", "context", "search_common_no_rg", "stats"),
        )
        assert "orient_task" in results
        orient_res = results["orient_task"]
        assert orient_res.status == "ok"
        assert orient_res.min_s <= orient_res.p50_s <= orient_res.p95_s <= orient_res.max_s
        if sys.platform in {"darwin", "linux"}:
            assert orient_res.peak_rss_bytes is not None
            assert orient_res.peak_rss_bytes > 0

        # Test rg-visible vs rg-hidden when rg is installed
        if shutil.which("rg") is not None:
            rg_results = measure_hotpath_suite(
                workload=workload,
                repeat=1,
                timeout_s=60.0,
                operations=("search_common_rg", "search_common_no_rg"),
            )
            assert rg_results["search_common_rg"].variant == "rg_visible"
            assert rg_results["search_common_no_rg"].variant == "rg_hidden"

        # Test wall-clock timeout handling (AC-5 / R-2.7)
        timeout_res = measure_hotpath_suite(
            workload=workload,
            repeat=1,
            timeout_s=0.001,
            operations=("lint_strict",),
        )
        assert timeout_res["lint_strict"].status == "timeout"


class TestMcpSoak:
    """AC-3 / R-2.2: Persistent MCP stdio server startup, call latency, and RSS checkpoints."""

    def test_mcp_stdio_soak_on_xs(self, tmp_path: Path) -> None:
        workload = generate_workload(tier="XS", seed=42, out_dir=tmp_path / "xs_mcp")
        soak_res = measure_mcp_soak(
            repo_dir=workload.repo_dir,
            soak_calls=6,
            repeat=2,
        )
        assert soak_res.startup_s > 0.0
        assert soak_res.orient_stats.p50_s > 0.0
        assert soak_res.context_stats.p50_s > 0.0
        assert soak_res.soak_calls == 6
        assert len(soak_res.call_latencies_s) == 6
        assert soak_res.rss_before_bytes is None or soak_res.rss_before_bytes > 0
        assert soak_res.rss_mid_bytes is None or soak_res.rss_mid_bytes > 0
        assert soak_res.rss_after_bytes is None or soak_res.rss_after_bytes > 0


class TestSilentTimeoutsAndFootprint:
    """AC-5 / AC-6: Silent engine-timeout degradations and context footprint."""

    def test_silent_timeout_degradation_detector(self) -> None:
        detector = SilentDegradationDetector()

        lint_breach = detector.check_lint_output(
            '{"status": "ok", "timeout_reached": true, "issues": []}'
        )
        assert lint_breach is not None
        assert lint_breach.operation == "lint"

        orient_breach = detector.check_orient_output(
            "## Handoff Freshness\nStatus: unverified\ncode_digest: unknown\n",
            expected_fresh_handoff=True,
        )
        assert orient_breach is not None
        assert orient_breach.operation == "orient"

        sc_breach = detector.check_session_commit_output(
            "Error: git_status_verification_failed while checking workspace"
        )
        assert sc_breach is not None
        assert sc_breach.operation == "session-commit"

        clean = detector.check_lint_output('{"status": "ok", "timeout_reached": false}')
        assert clean is None

    def test_context_footprint_and_zero_inlining_cliff(self, tmp_path: Path) -> None:
        workload = generate_workload(tier="XS", seed=42, out_dir=tmp_path / "xs_fp")
        fp = collect_context_footprint(
            repo_dir=workload.repo_dir,
            task="Understand synthetic component architecture",
            paths=("src/pkg_0000/mod_0000.py",),
            article_count=workload.tier.articles,
        )
        assert fp.orient_chars > 0
        assert fp.orient_tokens == (fp.orient_chars + 3) // 4
        assert fp.index_lines > 0
        assert fp.index_bytes > 0
        assert 0.0 < fp.index_share <= 1.0
        assert fp.inlined_articles >= 1
        assert fp.truncated is False
        assert fp.zero_inlining_cliff is False
        assert fp.projected_articles_at_150_lines > 0
        assert fp.projected_articles_at_500_lines > fp.projected_articles_at_150_lines

        # Synthetic zero-inlining cliff check
        synthetic_orient = (
            "# Orient\n"
            "## 🚨 Mandatory Reading Manifest (Must Read Before Editing)\n"
            "- **`features/feat-0000.md`**: Feature summary\n"
            "- **`features/feat-0001.md`**: Feature summary\n"
        )
        parsed = parse_orient_output(synthetic_orient)
        assert parsed.inlined_articles == 0
        assert parsed.manifest_articles == 2
        assert parsed.truncated is True
        assert parsed.zero_inlining_cliff is True
