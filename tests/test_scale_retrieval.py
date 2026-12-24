"""Offline unit tests for SPEC-018 Capability 4 (Retrieval quality & vendored anchor)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from benchmarks.scale.footprint import parse_orient_output
from benchmarks.scale.models import GeneratedWorkload
from benchmarks.scale.retrieval import (
    ANCHOR_DIR,
    QUERY_CLASSES,
    RetrievalQuery,
    evaluate_anchor_retrieval,
    evaluate_retrieval,
    generate_synthetic_queries,
    load_anchor_queries,
    parse_context_output,
    score_ranked_predictions,
)


class TestRetrievalMetricsAndParsers:
    """Unit tests for context/orient parsers and retrieval metrics edge cases."""

    def test_parse_context_and_orient_exclusions(self) -> None:
        context_stdout = (
            "# Context Retrieval Report\n"
            "## Artículos de máxima relevancia:\n"
            '1. `features/feat-0000.md` (Score: 18.50) - Hits: `ledger`\n'
            '2. `decisions/adr-0000.md` (Score: 12.00) - Hits: `graph:1-hop ADR expansion`\n'
        )
        assert parse_context_output(context_stdout) == [
            "features/feat-0000.md",
            "decisions/adr-0000.md",
        ]

        orient_stdout = (
            "### === Article: features/feat-0000.md ===\n"
            "body\n"
            "## 🚨 Mandatory Reading Manifest (Must Read Before Editing)\n"
            "- **`architecture/arch-0000.md`**: Arch summary\n"
            "- **`INDEX.md`**: Index\n"
            "- **`SCHEMA.md`**: Schema\n"
            "## Unread active articles\n"
            "- `topics/topic-0000.md`\n"
        )
        parsed = parse_orient_output(orient_stdout)
        assert list(parsed.ranked_paths) == [
            "features/feat-0000.md",
            "architecture/arch-0000.md",
        ]

    def test_metric_edge_cases_empty_and_negative_queries(self) -> None:
        queries = [
            RetrievalQuery(
                query_id="q1",
                query_class="exact-vocabulary",
                task="ledger settlement",
                paths=(),
                expected_articles=("features/feat-0000.md",),
                expected_adrs=("decisions/adr-0000.md",),
            ),
            RetrievalQuery(
                query_id="q2",
                query_class="exact-vocabulary",
                task="missing term",
                paths=(),
                expected_articles=("features/feat-0001.md",),
                expected_adrs=(),
            ),
            RetrievalQuery(
                query_id="q3",
                query_class="distractor-heavy",
                task="nonexistent quantum flux",
                paths=(),
                expected_articles=(),
                expected_adrs=(),
                is_negative=True,
            ),
        ]
        preds = {
            "q1": ["architecture/arch-0000.md", "features/feat-0000.md", "decisions/adr-0000.md"],
            "q2": [],
            "q3": ["features/feat-0000.md"],
        }
        report = score_ranked_predictions(queries=queries, predictions=preds)
        exact = report["exact-vocabulary"]
        assert exact.recall_at_3 == 0.5
        assert exact.recall_at_10 == 0.5
        assert exact.mrr_at_10 == 0.25
        assert exact.zero_result_rate == 0.5
        assert exact.adr_expansion_recall == 1.0

        distractor = report["distractor-heavy"]
        assert distractor.false_positive_rate == 1.0


class TestSyntheticRetrievalEvaluation:
    """AC-7: 5-class retrieval evaluation on XS synthetic workload."""

    def test_xs_retrieval_evaluator_all_classes_and_determinism(
        self, xs_workload: GeneratedWorkload
    ) -> None:
        q_a = generate_synthetic_queries(xs_workload.ground_truth, seed=42, per_class=1)
        q_b = generate_synthetic_queries(xs_workload.ground_truth, seed=42, per_class=1)
        assert q_a == q_b
        assert {q.query_class for q in q_a} == set(QUERY_CLASSES)

        res = evaluate_retrieval(
            repo_dir=xs_workload.repo_dir,
            queries=q_a,
            top_n=10,
        )
        assert set(res.context_by_class.keys()) == set(QUERY_CLASSES)
        assert set(res.orient_by_class.keys()) == set(QUERY_CLASSES)

        assert res.context_by_class["explicit-paths"].recall_at_4 == 1.0
        assert res.orient_by_class["explicit-paths"].recall_at_4 == 1.0

        for metrics in (*res.context_by_class.values(), *res.orient_by_class.values()):
            assert 0.0 <= metrics.recall_at_3 <= 1.0
            assert 0.0 <= metrics.recall_at_4 <= 1.0
            assert 0.0 <= metrics.recall_at_5 <= 1.0
            assert 0.0 <= metrics.recall_at_10 <= 1.0
            assert 0.0 <= metrics.mrr_at_10 <= 1.0
            assert 0.0 <= metrics.zero_result_rate <= 1.0
            assert 0.0 <= metrics.false_positive_rate <= 1.0


class TestVendoredAnchorCorpus:
    """AC-7 / AC-8: Vendored 30-query anchor corpus offline validation (isolated temp copy)."""

    def test_anchor_corpus_structure_lint_and_evaluation(self, tmp_path: Path) -> None:
        anchor_repo = ANCHOR_DIR / "repo"
        queries_file = ANCHOR_DIR / "queries.json"
        assert anchor_repo.is_dir()
        assert queries_file.is_file()

        queries = load_anchor_queries()
        assert len(queries) >= 30
        assert {q.query_class for q in queries} == set(QUERY_CLASSES)

        # Lint in temp copy so anchor_repo working tree is never polluted
        tmp_anchor = tmp_path / "anchor_copy"
        shutil.copytree(anchor_repo, tmp_anchor)
        # Pin source-file mtimes in the temp copy below article last_updated so
        # timestamp-fallback drift stays clean under strict C-1 promotion.
        pinned_mtime = 1577836800.0  # 2020-01-01 UTC
        for src_file in tmp_anchor.rglob("*"):
            if src_file.is_file():
                os.utime(src_file, (pinned_mtime, pinned_mtime))
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "brain79",
                "--project-root",
                str(tmp_anchor),
                "lint",
                "--strict",
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"anchor lint failed: {proc.stdout}\n{proc.stderr}"
        payload = json.loads(proc.stdout)
        blocking = [
            i
            for i in payload.get("issues", [])
            if i.get("severity") in {"critical", "error", "warning"}
            or i.get("rule") == "orphan_article"
        ]
        assert blocking == []

        res = evaluate_retrieval(repo_dir=tmp_anchor, queries=queries[:1], top_n=10)
        assert len(res.context_by_class) >= 1
        assert len(res.orient_by_class) >= 1
