"""Offline unit tests for SPEC-018 Capability 1 (Deterministic Synthetic Workload Generator)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from benchmarks.scale.generator import (
    GeneratorDefectError,
    compute_tracked_sha256_manifest,
    generate_workload,
)
from benchmarks.scale.models import GroundTruthManifest, TierSpec
from benchmarks.scale.tiers import SCALE_TIERS, get_tier_spec


class TestTierDefinitions:
    """AC-1: All 7 scale tiers are defined with exact SPEC-018 parameters."""

    def test_all_seven_tiers_present_with_exact_counts(self) -> None:
        expected = {
            "XS": (10, 100, 20, 2),
            "S": (50, 1_000, 200, 10),
            "M": (120, 10_000, 1_000, 25),
            "L": (500, 50_000, 2_000, 80),
            "XL": (2_000, 100_000, 5_000, 250),
            "P_files": (50, 50_000, 500, 10),
            "P_articles": (500, 1_000, 500, 80),
        }
        assert set(SCALE_TIERS.keys()) == set(expected.keys())
        for name, (articles, source_files, git_commits, adrs) in expected.items():
            spec = get_tier_spec(name)
            assert isinstance(spec, TierSpec)
            assert spec.name == name
            assert spec.articles == articles
            assert spec.source_files == source_files
            assert spec.git_commits == git_commits
            assert spec.adrs == adrs

    def test_scale_allowlist_and_schema_override(self) -> None:
        for small_tier in ("XS", "S", "M", "P_files"):
            spec = get_tier_spec(small_tier)
            assert "index_size_limit" not in spec.lint_allowlist
            assert spec.index_max_lines_override is None

        for large_tier in ("L", "XL", "P_articles"):
            spec = get_tier_spec(large_tier)
            assert "index_size_limit" in spec.lint_allowlist
            assert spec.index_max_lines_override == 500


class TestDeterminismAndCalibration:
    """AC-1: Deterministic generation, calibration, DAGs, handoffs, and ground truth."""

    def test_xs_determinism_across_workspaces_and_dates(
        self, tmp_path: Path, xs_workload: object
    ) -> None:
        from benchmarks.scale.models import GeneratedWorkload

        assert isinstance(xs_workload, GeneratedWorkload)
        dir_b = tmp_path / "run_b"
        dir_c = tmp_path / "run_c"

        res_b = generate_workload(
            tier="XS",
            seed=42,
            fixed_date="2026-01-15",
            out_dir=dir_b,
            simulated_wall_date="2026-09-20",
        )
        res_c = generate_workload(
            tier="XS",
            seed=99,
            fixed_date="2026-01-15",
            out_dir=dir_c,
        )

        manifest_a = compute_tracked_sha256_manifest(xs_workload.repo_dir)
        manifest_b = compute_tracked_sha256_manifest(res_b.repo_dir)
        manifest_c = compute_tracked_sha256_manifest(res_c.repo_dir)

        assert manifest_a == manifest_b
        assert len(manifest_a) > 0
        assert manifest_a != manifest_c

        # Verify commit count and tier counts
        commit_count = int(
            subprocess.check_output(
                ["git", "rev-list", "--count", "HEAD"],
                cwd=xs_workload.repo_dir,
                text=True,
            ).strip()
        )
        assert commit_count == 20

        gt = xs_workload.ground_truth
        assert isinstance(gt, GroundTruthManifest)
        assert len(gt.file_to_article) == 100
        assert len(gt.articles) == 10
        assert len(gt.adrs) == 2

        # Verify depth >= 3 diamond umbrella DAG
        assert gt.max_umbrella_depth >= 3
        assert gt.diamond_merge_count >= 1

        # Verify handoffs: 1 fresh current-branch + >= 2 historical/foreign-branch
        handoff_files = sorted((xs_workload.repo_dir / ".brain-79" / "handoffs").glob("*.md"))
        assert len(handoff_files) >= 3

        # Verify every source file maps to an existing governing article
        for src_rel, art_rel in gt.file_to_article.items():
            assert (xs_workload.repo_dir / src_rel).is_file()
            assert (xs_workload.repo_dir / ".brain-79" / art_rel).is_file()
            assert art_rel in gt.articles
            assert len(gt.articles[art_rel].topic_vocabulary) > 0


class TestCleanBaselineAndFailClosed:
    """AC-2 & AC-3: Clean baseline lint invariant and fail-closed defect handling."""

    def test_xs_clean_baseline_lint_strict(self, xs_workload: object) -> None:
        from benchmarks.scale.models import GeneratedWorkload

        assert isinstance(xs_workload, GeneratedWorkload)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "brain79",
                "--project-root",
                str(xs_workload.repo_dir),
                "lint",
                "--strict",
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"lint failed: {proc.stdout}\n{proc.stderr}"
        payload = json.loads(proc.stdout)
        issues = payload.get("issues", [])
        critical_or_warning = [
            i for i in issues if i.get("severity") in {"critical", "error", "warning"}
        ]
        assert critical_or_warning == []
        orphans = [i for i in issues if i.get("rule") == "orphan_article"]
        assert orphans == []

    def test_generator_defect_fails_closed_and_retains_workspace(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from benchmarks.scale import generator as gen_mod

        orig_render = gen_mod._render_article_markdown

        def _broken_render(*args: object, **kwargs: object) -> str:
            text = orig_render(*args, **kwargs)  # type: ignore[arg-type]
            # Remove summary: from frontmatter to trigger strict lint error
            return "\n".join(
                line for line in text.splitlines() if not line.startswith("summary:")
            ) + "\n"

        monkeypatch.setattr(gen_mod, "_render_article_markdown", _broken_render)

        out_dir = tmp_path / "broken_xs"
        with pytest.raises(GeneratorDefectError):
            generate_workload(
                tier="XS",
                seed=42,
                fixed_date="2026-01-15",
                out_dir=out_dir,
            )

        # Workspace must be retained for forensics, and no ground-truth manifest emitted
        repo_dir = out_dir / "repo"
        assert repo_dir.is_dir()
        assert not (out_dir / "ground_truth.json").exists()

    def test_temp_workspace_isolation_when_out_dir_omitted(self, xs_workload: object) -> None:
        from benchmarks.scale.models import GeneratedWorkload

        assert isinstance(xs_workload, GeneratedWorkload)
        assert xs_workload.repo_dir.is_dir()
        host_root = Path(__file__).resolve().parent.parent
        assert not xs_workload.repo_dir.resolve().is_relative_to(host_root)

    def test_cli_mode_generate_retains_workspace_and_allowlist_works(self, tmp_path: Path) -> None:
        out_dir = tmp_path / "cli_gen"
        out_dir.mkdir()
        script = Path(__file__).resolve().parent.parent / "scripts" / "run_scale_benchmark.py"
        proc = subprocess.run(
            [
                sys.executable,
                str(script),
                "--mode",
                "generate",
                "--tiers",
                "XS",
                "--seed",
                "42",
                "--out",
                str(out_dir),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stderr
        assert (out_dir / "workspace_XS" / "repo").is_dir()
        assert (out_dir / "workspace_XS" / "ground_truth.json").is_file()
