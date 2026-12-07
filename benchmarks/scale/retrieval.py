"""Retrieval quality evaluator and synthetic/anchor query runner (SPEC-018 Capability 4)."""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from benchmarks.scale.footprint import parse_orient_output
from benchmarks.scale.models import GroundTruthManifest

ANCHOR_DIR: Path = Path(__file__).resolve().parent / "anchor"

QUERY_CLASSES: tuple[str, ...] = (
    "explicit-paths",
    "embedded-paths",
    "exact-vocabulary",
    "vocabulary-mismatch",
    "distractor-heavy",
)

_CONTEXT_RANK_RE = re.compile(r"^\d+\.\s+`([^`]+)`\s+\(Score:", re.MULTILINE)

# Seeded synonym map whose terms are intentionally absent from generated articles
_SYNONYM_MAP: dict[str, str] = {
    "ledger": "accounting journal book",
    "settlement": "finality payout disbursement",
    "clearing": "netting reconciliation sweep",
    "custody": "safekeeping vaulting",
    "escrow": "impoundment fiduciary hold",
    "invoice": "billing statement receivable",
    "payroll": "compensation wage disbursement",
    "treasury": "cashflow liquidity desk",
    "liquidity": "solvency cash buffer",
    "margin": "leverage collateralization",
    "collateral": "pledge security deposit",
    "audit": "inspection attestation review",
    "compliance": "regulatory adherence",
    "fraud": "anomaly abuse detection",
    "kyc": "identity onboarding verification",
    "sanctions": "embargo watchlist screening",
    "routing": "dispatch pathing",
    "gateway": "ingress proxy endpoint",
    "webhook": "callback notification push",
    "scheduler": "cron timer orchestration",
    "compaction": "coalescing defragmentation",
    "sharding": "horizontal partitioning",
    "replication": "mirroring follower sync",
    "partition": "bucket segment split",
    "consensus": "agreement leader election",
    "encryption": "cryptography ciphering",
    "keystore": "secrets vault",
    "rotation": "key rollover renewal",
    "session": "login state context",
    "tokenization": "surrogate masking",
    "throttle": "rate limiting shaping",
    "circuit": "breakertrip isolation",
    "fallback": "degraded bypass",
    "observability": "diagnostics instrumentation",
    "metrics": "counters histograms",
    "tracing": "spans causality",
    "alerting": "paging notification",
    "retention": "ttl expiry policy",
    "archival": "cold storage",
    "migration": "schema upgrade rollout",
}


@dataclass(frozen=True)
class RetrievalQuery:
    """One labeled retrieval evaluation query."""

    query_id: str
    query_class: str
    task: str
    paths: tuple[str, ...]
    expected_articles: tuple[str, ...]
    expected_adrs: tuple[str, ...] = ()
    is_negative: bool = False


@dataclass(frozen=True)
class ClassRetrievalMetrics:
    """Aggregated retrieval metrics for a single query class."""

    query_class: str
    query_count: int
    recall_at_3: float
    recall_at_4: float
    recall_at_5: float
    recall_at_10: float
    mrr_at_10: float
    zero_result_rate: float
    false_positive_rate: float
    adr_expansion_recall: float | None


@dataclass(frozen=True)
class RetrievalEvaluationResult:
    """Combined retrieval metrics for `context` and `orient`."""

    total_queries: int
    context_by_class: dict[str, ClassRetrievalMetrics]
    orient_by_class: dict[str, ClassRetrievalMetrics]


def parse_context_output(stdout: str) -> list[str]:
    """Extract ordered ranked article paths from `brain79 context` output."""
    excluded = {"INDEX.md", "SCHEMA.md"}
    return [p for p in _CONTEXT_RANK_RE.findall(stdout) if p not in excluded]


def generate_synthetic_queries(
    ground_truth: GroundTruthManifest,
    *,
    seed: int = 42,
    per_class: int = 5,
) -> list[RetrievalQuery]:
    """Deterministically generate a 5-class stratified query suite from ground truth."""
    rng = random.Random(seed)
    src_items = sorted(ground_truth.file_to_article.items())
    if not src_items:
        raise ValueError("GroundTruthManifest contains no source files")

    queries: list[RetrievalQuery] = []
    q_idx = 0

    for cls in QUERY_CLASSES:
        for i in range(per_class):
            q_idx += 1
            src_rel, art_rel = src_items[(i * 7 + rng.randint(0, len(src_items) - 1)) % len(src_items)]
            art_meta = ground_truth.articles[art_rel]
            vocab = art_meta.topic_vocabulary
            adrs = art_meta.linked_adrs

            if cls == "explicit-paths":
                queries.append(
                    RetrievalQuery(
                        query_id=f"syn-{q_idx:03d}",
                        query_class=cls,
                        task="Update module implementation",
                        paths=(src_rel,),
                        expected_articles=(art_rel,),
                        expected_adrs=adrs,
                    )
                )
            elif cls == "embedded-paths":
                queries.append(
                    RetrievalQuery(
                        query_id=f"syn-{q_idx:03d}",
                        query_class=cls,
                        task=f"Investigate behavior in {src_rel} before refactoring",
                        paths=(),
                        expected_articles=(art_rel,),
                        expected_adrs=adrs,
                    )
                )
            elif cls == "exact-vocabulary":
                terms = " ".join(vocab)
                queries.append(
                    RetrievalQuery(
                        query_id=f"syn-{q_idx:03d}",
                        query_class=cls,
                        task=f"Review {terms} invariants",
                        paths=(),
                        expected_articles=(art_rel,),
                        expected_adrs=adrs,
                    )
                )
            elif cls == "vocabulary-mismatch":
                syn = _SYNONYM_MAP.get(vocab[0], "abstract domain workflow")
                queries.append(
                    RetrievalQuery(
                        query_id=f"syn-{q_idx:03d}",
                        query_class=cls,
                        task=f"Analyze {syn}",
                        paths=(),
                        expected_articles=(art_rel,),
                        expected_adrs=adrs,
                    )
                )
            elif cls == "distractor-heavy":
                if i == per_class - 1:
                    # Negative query with no expected governing article
                    queries.append(
                        RetrievalQuery(
                            query_id=f"syn-{q_idx:03d}",
                            query_class=cls,
                            task="xylophone astrophysics nebula",
                            paths=(),
                            expected_articles=(),
                            expected_adrs=(),
                            is_negative=True,
                        )
                    )
                else:
                    queries.append(
                        RetrievalQuery(
                            query_id=f"syn-{q_idx:03d}",
                            query_class=cls,
                            task=f"telemetry checkpoint {vocab[0]}",
                            paths=(),
                            expected_articles=(art_rel,),
                            expected_adrs=adrs,
                        )
                    )
    return queries


def load_anchor_queries(queries_path: Path | None = None) -> list[RetrievalQuery]:
    """Load the vendored 30-query anchor corpus from JSON."""
    path = queries_path or (ANCHOR_DIR / "queries.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        RetrievalQuery(
            query_id=str(item["query_id"]),
            query_class=str(item["query_class"]),
            task=str(item["task"]),
            paths=tuple(item.get("paths", ())),
            expected_articles=tuple(item.get("expected_articles", ())),
            expected_adrs=tuple(item.get("expected_adrs", ())),
            is_negative=bool(item.get("is_negative", False)),
        )
        for item in raw
    ]


def score_ranked_predictions(
    *,
    queries: list[RetrievalQuery],
    predictions: dict[str, list[str]],
) -> dict[str, ClassRetrievalMetrics]:
    """Compute Recall@k, MRR@10, zero-result rate, FP rate, and ADR recall per class."""
    by_class: dict[str, list[RetrievalQuery]] = {}
    for q in queries:
        by_class.setdefault(q.query_class, []).append(q)

    metrics_by_class: dict[str, ClassRetrievalMetrics] = {}
    for cls, cls_queries in by_class.items():
        pos_queries = [q for q in cls_queries if not q.is_negative and q.expected_articles]
        neg_queries = [q for q in cls_queries if q.is_negative]

        r3_hits = 0
        r4_hits = 0
        r5_hits = 0
        r10_hits = 0
        rr_sum = 0.0
        zero_results = 0

        adr_total = 0
        adr_hits = 0

        for q in pos_queries:
            ranked = predictions.get(q.query_id, [])
            if not ranked:
                zero_results += 1
            expected = set(q.expected_articles)
            if any(p in expected for p in ranked[:3]):
                r3_hits += 1
            if any(p in expected for p in ranked[:4]):
                r4_hits += 1
            if any(p in expected for p in ranked[:5]):
                r5_hits += 1
            if any(p in expected for p in ranked[:10]):
                r10_hits += 1
                for rank_idx, p in enumerate(ranked[:10], start=1):
                    if p in expected:
                        rr_sum += 1.0 / rank_idx
                        break

            if q.expected_adrs:
                adr_total += 1
                if any(a in set(ranked[:10]) for a in q.expected_adrs):
                    adr_hits += 1

        fp_count = sum(1 for q in neg_queries if len(predictions.get(q.query_id, [])) > 0)
        n_pos = len(pos_queries)
        n_neg = len(neg_queries)

        metrics_by_class[cls] = ClassRetrievalMetrics(
            query_class=cls,
            query_count=len(cls_queries),
            recall_at_3=round(r3_hits / n_pos, 4) if n_pos else 0.0,
            recall_at_4=round(r4_hits / n_pos, 4) if n_pos else 0.0,
            recall_at_5=round(r5_hits / n_pos, 4) if n_pos else 0.0,
            recall_at_10=round(r10_hits / n_pos, 4) if n_pos else 0.0,
            mrr_at_10=round(rr_sum / n_pos, 4) if n_pos else 0.0,
            zero_result_rate=round(zero_results / n_pos, 4) if n_pos else 0.0,
            false_positive_rate=round(fp_count / n_neg, 4) if n_neg else 0.0,
            adr_expansion_recall=round(adr_hits / adr_total, 4) if adr_total else None,
        )

    return metrics_by_class


def evaluate_retrieval(
    *,
    repo_dir: Path,
    queries: list[RetrievalQuery],
    top_n: int = 10,
) -> RetrievalEvaluationResult:
    """Run `brain79 context` and `brain79 orient` on every query and score results."""
    base = [sys.executable, "-m", "brain79", "--project-root", str(repo_dir)]
    context_preds: dict[str, list[str]] = {}
    orient_preds: dict[str, list[str]] = {}

    utf8_env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    for q in queries:
        ctx_cmd = [*base, "context", q.task, "--top-n", str(top_n)]
        if q.paths:
            ctx_cmd.extend(["--paths", *q.paths])
        ctx_proc = subprocess.run(
            ctx_cmd,
            cwd=repo_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=utf8_env,
        )
        context_preds[q.query_id] = (
            parse_context_output(ctx_proc.stdout) if ctx_proc.returncode == 0 else []
        )

        ori_cmd = [*base, "orient", "--task", q.task, "--max-articles", str(top_n)]
        if q.paths:
            ori_cmd.extend(["--paths", *q.paths])
        ori_proc = subprocess.run(
            ori_cmd,
            cwd=repo_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=utf8_env,
        )
        orient_preds[q.query_id] = (
            list(parse_orient_output(ori_proc.stdout).ranked_paths)
            if ori_proc.returncode == 0
            else []
        )

    return RetrievalEvaluationResult(
        total_queries=len(queries),
        context_by_class=score_ranked_predictions(queries=queries, predictions=context_preds),
        orient_by_class=score_ranked_predictions(queries=queries, predictions=orient_preds),
    )


def evaluate_anchor_retrieval(
    *,
    queries: list[RetrievalQuery] | None = None,
    top_n: int = 10,
) -> RetrievalEvaluationResult:
    """Evaluate retrieval on an isolated temp copy of `ANCHOR_DIR / 'repo'` (never mutating git tree)."""
    q_list = queries if queries is not None else load_anchor_queries()
    with tempfile.TemporaryDirectory(prefix="brain79_anchor_", ignore_cleanup_errors=True) as tmp_dir:
        tmp_repo = Path(tmp_dir) / "repo"
        shutil.copytree(ANCHOR_DIR / "repo", tmp_repo)
        return evaluate_retrieval(repo_dir=tmp_repo, queries=q_list, top_n=top_n)
