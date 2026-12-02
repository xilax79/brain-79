"""Offline unit tests for SPEC-018 Capabilities 6 & 7 (Evaluator, CLI, and CI Smoke)."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from benchmarks.scale.evaluator import (
    SCHEMA_VERSION,
    WaiverError,
    evaluate_results,
    load_and_validate_waivers,
    render_markdown_report,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_scale_benchmark.py"
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "scale-smoke.yml"


def _sample_results_fixture(*, l_index_breach: bool = True, unstable_s: bool = False) -> dict[str, object]:
    """Build a minimal schema-valid results payload for evaluator unit tests."""
    return {
        "schema_version": SCHEMA_VERSION,
        "environment": {
            "os_name": "Linux",
            "os_release": "6.8.0",
            "machine": "x86_64",
            "cpu_count": 4,
            "python_version": "3.11.13",
            "git_version": "git version 2.43.0",
            "rg_version": "ripgrep 14.1.0",
            "brain79_version": "0.18.0",
            "repo_commit": "abc1234",
            "seed": 42,
            "fixed_date": "2026-01-15",
        },
        "tiers": {
            "S": {
                "articles": 50,
                "source_files": 1000,
                "hotpath": {
                    "orient_task": {"p95_s": 0.8, "p50_s": 0.5, "unstable": unstable_s, "peak_rss_bytes": 64_000_000, "status": "ok", "degradations": []},
                    "context": {"p95_s": 0.5, "p50_s": 0.3, "unstable": False, "peak_rss_bytes": 60_000_000, "status": "ok", "degradations": []},
                    "search_common_rg": {"p95_s": 0.2, "p50_s": 0.1, "unstable": False, "peak_rss_bytes": 40_000_000, "status": "ok", "degradations": []},
                    "lint_strict": {"p95_s": 2.0, "p50_s": 1.5, "unstable": False, "peak_rss_bytes": 70_000_000, "status": "ok", "degradations": []},
                    "ci_check_10": {"p95_s": 3.0, "p50_s": 2.0, "unstable": False, "peak_rss_bytes": 70_000_000, "status": "ok", "degradations": []},
                    "session_commit_standard": {"p95_s": 1.0, "p50_s": 0.7, "unstable": False, "peak_rss_bytes": 50_000_000, "status": "ok", "degradations": []},
                    "session_commit_verified": {"p95_s": 1.5, "p50_s": 1.0, "unstable": False, "peak_rss_bytes": 55_000_000, "status": "ok", "degradations": []},
                },
                "footprint": {
                    "orient_tokens": 4000,
                    "index_lines": 74,
                    "index_share": 0.12,
                    "inlined_articles": 4,
                    "zero_inlining_cliff": False,
                },
                "retrieval": {
                    "explicit-paths": {"recall_at_4": 1.0},
                    "embedded-paths": {"recall_at_4": 0.95},
                    "exact-vocabulary": {"recall_at_4": 0.90},
                    "distractor-heavy": {"recall_at_4": 0.80},
                },
                "lint_clean": True,
            },
            "M": {
                "articles": 120,
                "source_files": 10000,
                "hotpath": {
                    "orient_task": {"p95_s": 1.2, "p50_s": 0.9, "unstable": False, "peak_rss_bytes": 100_000_000, "status": "ok", "degradations": []},
                    "context": {"p95_s": 0.9, "p50_s": 0.6, "unstable": False, "peak_rss_bytes": 90_000_000, "status": "ok", "degradations": []},
                    "search_common_rg": {"p95_s": 0.4, "p50_s": 0.2, "unstable": False, "peak_rss_bytes": 50_000_000, "status": "ok", "degradations": []},
                    "lint_strict": {"p95_s": 6.0, "p50_s": 4.0, "unstable": False, "peak_rss_bytes": 110_000_000, "status": "ok", "degradations": []},
                    "ci_check_10": {"p95_s": 8.0, "p50_s": 5.0, "unstable": False, "peak_rss_bytes": 110_000_000, "status": "ok", "degradations": []},
                    "session_commit_standard": {"p95_s": 2.0, "p50_s": 1.5, "unstable": False, "peak_rss_bytes": 80_000_000, "status": "ok", "degradations": []},
                    "session_commit_verified": {"p95_s": 3.0, "p50_s": 2.0, "unstable": False, "peak_rss_bytes": 85_000_000, "status": "ok", "degradations": []},
                },
                "soak": {"rss_growth_bytes": 8_000_000},
                "footprint": {
                    "orient_tokens": 9000,
                    "index_lines": 144,
                    "index_share": 0.20,
                    "inlined_articles": 4,
                    "zero_inlining_cliff": False,
                },
                "retrieval": {
                    "explicit-paths": {"recall_at_4": 1.0},
                    "embedded-paths": {"recall_at_4": 0.92},
                    "exact-vocabulary": {"recall_at_4": 0.85},
                    "distractor-heavy": {"recall_at_4": 0.75},
                },
                "concurrency": {
                    "sustainable_throughput_pr_per_h": 45.0,
                    "unresolved_index_or_lock_conflicts": 0,
                    "silent_drift_articles": 0,
                    "re_verified_share": 0.02,
                },
                "lint_clean": True,
            },
            "L": {
                "articles": 500,
                "source_files": 50000,
                "hotpath": {
                    "orient_task": {"p95_s": 3.0, "p50_s": 2.0, "unstable": False, "peak_rss_bytes": 200_000_000, "status": "ok", "degradations": []},
                    "lint_strict": {"p95_s": 30.0, "p50_s": 25.0, "unstable": False, "peak_rss_bytes": 250_000_000, "status": "ok", "degradations": []},
                },
                "footprint": {
                    "orient_tokens": 12000,
                    "index_lines": 524 if l_index_breach else 140,
                    "index_share": 0.35 if l_index_breach else 0.18,
                    "inlined_articles": 0 if l_index_breach else 4,
                    "zero_inlining_cliff": l_index_breach,
                },
                "lint_clean": not l_index_breach,
            },
        },
    }


class TestEvaluatorAndWaivers:
    """AC-9 / AC-10: Budgets, hypotheses H-1..H-8, wall map, and PyPI gate."""

    def test_budgets_hypotheses_wall_map_and_pypi_gate(self, tmp_path: Path) -> None:
        raw = _sample_results_fixture(l_index_breach=True)
        eval_blocked = evaluate_results(raw, project_root=REPO_ROOT)

        assert eval_blocked["pypi_gate"] == "BLOCKED"
        assert set(eval_blocked["hypotheses"].keys()) == {f"H-{i}" for i in range(1, 9)}
        assert eval_blocked["hypotheses"]["H-1"]["verdict"] == "CONFIRMED"
        assert eval_blocked["hypotheses"]["H-2"]["verdict"] == "CONFIRMED"
        assert any(w["requires_format_change"] for w in eval_blocked["wall_map"])

        # Invalid waiver pointing to non-existent ADR must fail closed
        bad_waiver = tmp_path / "bad_waivers.json"
        bad_waiver.write_text(
            json.dumps({"H-1": {"adr_path": "decisions/adr-999-missing.md", "status": "accepted"}}),
            encoding="utf-8",
        )
        with pytest.raises(WaiverError):
            load_and_validate_waivers(bad_waiver, project_root=REPO_ROOT)

        # Valid waiver pointing to an existing accepted ADR in .brain-79/decisions/
        valid_waiver = tmp_path / "valid_waivers.json"
        valid_waiver.write_text(
            json.dumps({
                "H-1": {"adr_path": "decisions/adr-023-external-drift-lockfile.md", "status": "accepted"},
                "H-2": {"adr_path": "decisions/adr-023-external-drift-lockfile.md", "status": "accepted"},
                "L:index_share": {"adr_path": "decisions/adr-023-external-drift-lockfile.md", "status": "accepted"},
                "L:zero_inlining_cliff": {"adr_path": "decisions/adr-023-external-drift-lockfile.md", "status": "accepted"},
                "L:lint_clean": {"adr_path": "decisions/adr-023-external-drift-lockfile.md", "status": "accepted"},
            }),
            encoding="utf-8",
        )
        waivers = load_and_validate_waivers(valid_waiver, project_root=REPO_ROOT)
        eval_open = evaluate_results(raw, waivers=waivers, project_root=REPO_ROOT)
        assert eval_open["pypi_gate"] == "OPEN"

        md = render_markdown_report(raw, eval_open)
        assert "# Scale stress test report" in md
        assert "## Wall map" in md
        assert "## Hypotheses (H-1 to H-8)" in md

        # Missing gating tier must fail closed (MISSING + BLOCKED)
        empty_eval = evaluate_results({"schema_version": SCHEMA_VERSION, "tiers": {}})
        assert empty_eval["pypi_gate"] == "BLOCKED"
        assert empty_eval["verdicts"]["S"]["orient_p95_s"]["status"] == "MISSING"

        # Scaling exponents computed when S and L are both present
        assert "orient_task" in eval_open["scaling_exponents"]["article_count"]
        assert "orient_task" in eval_open["scaling_exponents"]["file_count"]

        # Regression test (F-3): nested retrieval/concurrency schema from run_scale_benchmark.py
        nested_raw = _sample_results_fixture(l_index_breach=False)
        nested_raw["tiers"]["M"]["retrieval"] = {  # type: ignore[index]
            "context": {
                "explicit-paths": {"recall_at_4": 1.0},
                "embedded-paths": {"recall_at_4": 0.92},
                "exact-vocabulary": {"recall_at_4": 0.85},
                "distractor-heavy": {"recall_at_4": 0.75},
            },
            "orient": {"distractor-heavy": {"recall_at_4": 0.70}},
        }
        nested_raw["tiers"]["L"]["retrieval"] = {  # type: ignore[index]
            "context": {"distractor-heavy": {"recall_at_4": 0.30}},
            "orient": {"distractor-heavy": {"recall_at_4": 0.25}},
        }
        nested_raw["tiers"]["M"]["concurrency"] = {  # type: ignore[index]
            "squash_s1.1": {
                "sustainable_throughput_pr_per_h": 20.0,
                "unresolved_index_or_lock_conflicts": 3,
                "silent_drift_articles": 0,
                "conflicts_by_file": {"source": 2, "markdown": 1},
            },
            "squash_s0.0": {"re_verified_share": 0.20},
        }
        nested_eval = evaluate_results(nested_raw, project_root=REPO_ROOT)
        assert nested_eval["hypotheses"]["H-5"]["verdict"] == "CONFIRMED"
        assert nested_eval["hypotheses"]["H-6"]["verdict"] == "CONFIRMED"
        assert nested_eval["hypotheses"]["H-7"]["verdict"] == "CONFIRMED"


class TestCliAndErrorContract:
    """AC-11 / AC-12: End-to-end XS CLI execution and fault exit codes."""

    def test_xs_cli_end_to_end_under_30s(self, tmp_path: Path) -> None:
        out_dir = tmp_path / "xs_e2e"
        out_dir.mkdir()
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--mode",
                "all",
                "--tiers",
                "XS",
                "--seed",
                "42",
                "--fixed-date",
                "2026-01-15",
                "--repeat",
                "1",
                "--skip-concurrency",
                "--skip-soak",
                "--skip-anchor",
                "--out",
                str(out_dir),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, f"CLI failed: {proc.stdout}\n{proc.stderr}"
        results_file = out_dir / "results.json"
        report_file = out_dir / "report.md"
        assert results_file.is_file()
        assert report_file.is_file()
        data = json.loads(results_file.read_text(encoding="utf-8"))
        assert data["schema_version"] == SCHEMA_VERSION
        assert "XS" in data["tiers"]
        assert "context" in data["tiers"]["XS"]["retrieval"]
        assert "orient" in data["tiers"]["XS"]["retrieval"]
        assert "cpu_model" in data["environment"]
        assert "ram_bytes" in data["environment"]
        assert "filesystem_type" in data["environment"]
        assert "XS" in data["environment"]["tier_parameters"]

        # AC-10: two independent --mode all runs produce identical deterministic metrics
        out_dir_2 = tmp_path / "xs_e2e_2"
        out_dir_2.mkdir()
        proc2 = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--mode",
                "all",
                "--tiers",
                "XS",
                "--seed",
                "42",
                "--fixed-date",
                "2026-01-15",
                "--repeat",
                "1",
                "--skip-concurrency",
                "--skip-soak",
                "--skip-anchor",
                "--out",
                str(out_dir_2),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc2.returncode == 0
        data2 = json.loads((out_dir_2 / "results.json").read_text(encoding="utf-8"))
        assert data["tiers"]["XS"]["footprint"] == data2["tiers"]["XS"]["footprint"]
        assert data["tiers"]["XS"]["retrieval"] == data2["tiers"]["XS"]["retrieval"]
        assert data["tiers"]["XS"]["lint_clean"] == data2["tiers"]["XS"]["lint_clean"]

    def test_incremental_results_preserved_when_later_tier_fails(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, xs_workload: object
    ) -> None:
        from benchmarks.scale.generator import GeneratorDefectError
        from benchmarks.scale.models import GeneratedWorkload
        from scripts import run_scale_benchmark as rsb

        assert isinstance(xs_workload, GeneratedWorkload)
        call_count = 0

        def _fake_generate(*, tier: str, **kwargs: object) -> GeneratedWorkload:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return xs_workload
            raise GeneratorDefectError(f"Simulated defect on {tier}")

        monkeypatch.setattr(rsb, "generate_workload", _fake_generate)
        monkeypatch.setattr(rsb, "measure_hotpath_suite", lambda **kw: {})
        monkeypatch.setattr(
            rsb,
            "collect_context_footprint",
            lambda **kw: type("FP", (), {"__dict__": {"orient_tokens": 100}})(),
        )
        # Use dataclass-compatible object for asdict()
        from benchmarks.scale.footprint import ContextFootprint

        monkeypatch.setattr(
            rsb,
            "collect_context_footprint",
            lambda **kw: ContextFootprint(
                orient_chars=400,
                orient_tokens=100,
                index_lines=20,
                index_bytes=500,
                index_tokens=125,
                index_share=0.2,
                inlined_articles=2,
                manifest_articles=0,
                truncated=False,
                zero_inlining_cliff=False,
                projected_articles_at_150_lines=126,
                projected_articles_at_500_lines=476,
            ),
        )
        monkeypatch.setattr(
            rsb,
            "generate_synthetic_queries",
            lambda *a, **kw: [],
        )
        from benchmarks.scale.retrieval import RetrievalEvaluationResult

        monkeypatch.setattr(
            rsb,
            "evaluate_retrieval",
            lambda **kw: RetrievalEvaluationResult(
                total_queries=0, context_by_class={}, orient_by_class={}
            ),
        )

        out_dir = tmp_path / "inc_out"
        out_dir.mkdir()
        rc = rsb.main([
            "--mode",
            "all",
            "--tiers",
            "XS,S",
            "--repeat",
            "1",
            "--skip-concurrency",
            "--skip-soak",
            "--skip-anchor",
            "--keep-workspaces",
            "--out",
            str(out_dir),
        ])
        assert rc == 1
        saved = json.loads((out_dir / "results.json").read_text(encoding="utf-8"))
        assert "XS" in saved["tiers"]
        assert "S" not in saved["tiers"]

    def test_error_contract_exit_codes(self, tmp_path: Path) -> None:
        # 1. Invalid CLI argument -> exit 2
        proc_bad_arg = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--mode", "invalid_mode", "--out", str(tmp_path)],
            capture_output=True,
            text=True,
        )
        assert proc_bad_arg.returncode == 2

        # 2. Corrupt results.json in --mode evaluate -> exit 1
        corrupt_dir = tmp_path / "corrupt"
        corrupt_dir.mkdir()
        (corrupt_dir / "results.json").write_text("{not valid json", encoding="utf-8")
        proc_corrupt = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--mode", "evaluate", "--out", str(corrupt_dir)],
            capture_output=True,
            text=True,
        )
        assert proc_corrupt.returncode == 1

        # 3. --fail-on-breach with UNSTABLE gating metric -> exit 1
        breach_dir = tmp_path / "breach"
        breach_dir.mkdir()
        (breach_dir / "results.json").write_text(
            json.dumps(_sample_results_fixture(l_index_breach=False, unstable_s=True)),
            encoding="utf-8",
        )
        proc_fail = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_PATH),
                "--mode",
                "evaluate",
                "--out",
                str(breach_dir),
                "--fail-on-breach",
            ],
            capture_output=True,
            text=True,
        )
        assert proc_fail.returncode == 1

        # 4. Simulated OSError on output write -> exit 3 (read-only output dir)
        ro_dir = tmp_path / "readonly"
        ro_dir.mkdir()
        (ro_dir / "results.json").write_text(
            json.dumps(_sample_results_fixture(l_index_breach=False)),
            encoding="utf-8",
        )
        if os.name != "nt":
            os.chmod(ro_dir, 0o555)
            try:
                proc_oserr = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT_PATH),
                        "--mode",
                        "evaluate",
                        "--out",
                        str(ro_dir),
                    ],
                    capture_output=True,
                    text=True,
                )
                assert proc_oserr.returncode == 3
            finally:
                os.chmod(ro_dir, 0o755)

        # 5. Simulated SIGINT -> exit 130
        if os.name != "nt":
            proc_int = subprocess.Popen(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--mode",
                    "all",
                    "--tiers",
                    "XS",
                    "--repeat",
                    "5",
                    "--out",
                    str(tmp_path / "sigint_out"),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            try:
                proc_int.send_signal(signal.SIGINT)
                rc = proc_int.wait(timeout=10)
                assert rc in {130, -signal.SIGINT}
            finally:
                if proc_int.poll() is None:
                    proc_int.kill()


class TestCiSmokeWorkflow:
    """AC-11 / R-7.2: Multi-OS non-blocking Tier S smoke workflow."""

    def test_scale_smoke_workflow_yaml_structure(self) -> None:
        assert WORKFLOW_PATH.is_file()
        wf = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
        # YAML parses `on:` as True or "on"
        triggers = wf.get("on") or wf.get(True)
        assert "workflow_dispatch" in triggers
        assert "push" in triggers or "pull_request" in triggers

        jobs = wf["jobs"]
        smoke_job = jobs["scale-smoke"]
        assert smoke_job.get("continue-on-error") is True
        os_matrix = smoke_job["strategy"]["matrix"]["os"]
        assert "ubuntu-latest" in os_matrix
        assert "macos-latest" in os_matrix
        assert "windows-latest" in os_matrix

        raw_text = WORKFLOW_PATH.read_text(encoding="utf-8")
        assert "report.md" in raw_text
        assert "results.json" in raw_text
        assert "--repeat 5" in raw_text
