"""Budget evaluator, H-1..H-8 hypothesis verdicts, wall map, and report emitter (SPEC-018 Capability 6)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from benchmarks.scale.hotpath import fit_log_log_exponent

SCHEMA_VERSION = "1.0.0"


class WaiverError(ValueError):
    """Raised when a `--waivers-file` is malformed or references a non-accepted/missing ADR."""


# Ratified baseline budgets per tier (SPEC-018 R-6.1)
_TIER_BUDGETS: dict[str, dict[str, tuple[float, str, bool]]] = {
    # metric_key -> (threshold, remediation_phase, requires_format_change)
    "S": {
        "orient_p95_s": (2.0, "Phase 22", False),
        "context_p95_s": (1.5, "Phase 22", False),
        "search_rg_p95_s": (0.5, "Phase 22", False),
        "lint_p95_s": (6.0, "Phase 22", False),
        "ci_check_10_p95_s": (10.0, "Phase 22", False),
        "session_commit_std_p95_s": (3.0, "Phase 22", False),
        "session_commit_ver_p95_s": (4.0, "Phase 22", False),
        "peak_rss_bytes": (256.0 * 1024 * 1024, "Phase 22", False),
        "silent_degradations": (0.0, "Phase 22", False),
        "orient_tokens": (16_000.0, "Phase 19", True),
        "index_share": (0.25, "Phase 19", True),
        "zero_inlining_cliff": (0.0, "Phase 19", True),
        "lint_clean": (1.0, "Phase 19", True),
        "recall4_explicit_paths": (1.0, "Phase 22", False),
        "recall4_embedded_paths": (0.90, "Phase 22", False),
        "recall4_exact_vocab": (0.80, "Phase 22", False),
        "recall4_distractor": (0.70, "Phase 22", False),
    },
    "M": {
        "orient_p95_s": (2.0, "Phase 22", False),
        "context_p95_s": (1.5, "Phase 22", False),
        "search_rg_p95_s": (1.0, "Phase 22", False),
        "lint_p95_s": (15.0, "Phase 22", False),
        "ci_check_10_p95_s": (22.0, "Phase 22", False),
        "session_commit_std_p95_s": (5.0, "Phase 22", False),
        "session_commit_ver_p95_s": (8.0, "Phase 22", False),
        "peak_rss_bytes": (256.0 * 1024 * 1024, "Phase 22", False),
        "soak_rss_growth_bytes": (32.0 * 1024 * 1024, "Phase 22", False),
        "silent_degradations": (0.0, "Phase 22", False),
        "orient_tokens": (16_000.0, "Phase 19", True),
        "index_share": (0.25, "Phase 19", True),
        "zero_inlining_cliff": (0.0, "Phase 19", True),
        "lint_clean": (1.0, "Phase 19", True),
        "recall4_explicit_paths": (1.0, "Phase 22", False),
        "recall4_embedded_paths": (0.90, "Phase 22", False),
        "recall4_exact_vocab": (0.80, "Phase 22", False),
        "recall4_distractor": (0.70, "Phase 22", False),
        "throughput_pr_per_h": (25.0, "Phase 23", True),
        "unresolved_index_or_lock_conflicts": (0.0, "Phase 19", True),
        "silent_drift_articles": (0.0, "Phase 23", False),
        "re_verified_share": (0.05, "Phase 23", True),
    },
    "L": {
        "orient_p95_s": (4.0, "Phase 22", False),
        "context_p95_s": (3.0, "Phase 22", False),
        "search_rg_p95_s": (2.0, "Phase 22", False),
        "lint_p95_s": (60.0, "Phase 22", False),
        "ci_check_10_p95_s": (30.0, "Phase 22", False),
        "session_commit_std_p95_s": (10.0, "Phase 22", False),
        "session_commit_ver_p95_s": (15.0, "Phase 22", False),
        "peak_rss_bytes": (512.0 * 1024 * 1024, "Phase 22", False),
        "soak_rss_growth_bytes": (64.0 * 1024 * 1024, "Phase 22", False),
        "silent_degradations": (0.0, "Phase 22", False),
        "orient_tokens": (16_000.0, "Phase 19", True),
        "index_share": (0.25, "Phase 19", True),
        "zero_inlining_cliff": (0.0, "Phase 19", True),
        "lint_clean": (1.0, "Phase 19", True),
        "recall4_explicit_paths": (1.0, "Phase 22", False),
        "recall4_embedded_paths": (0.85, "Phase 22", False),
        "recall4_exact_vocab": (0.75, "Phase 22", False),
        "recall4_distractor": (0.50, "Phase 22", False),
        "throughput_pr_per_h": (25.0, "Phase 23", True),
        "unresolved_index_or_lock_conflicts": (0.0, "Phase 19", True),
        "silent_drift_articles": (0.0, "Phase 23", False),
        "re_verified_share": (0.05, "Phase 23", True),
    },
}

# Concurrency metrics that `--mode measure` never produces (SPEC-202612 Capability 6):
# non-gating under phase22_budget_gating, named here so the scope is explicit.
NON_MEASURED_CONCURRENCY_METRICS = frozenset({
    "throughput_pr_per_h",
    "unresolved_index_or_lock_conflicts",
    "silent_drift_articles",
    "re_verified_share",
})

# The eleven Capability 6 budgets (R-6.1..R-6.11), tier-expanded to 16 verdicts.
PHASE22_BUDGETS: tuple[tuple[str, str, str], ...] = (
    ("R-6.1", "M", "orient_p95_s"),
    ("R-6.2", "L", "orient_p95_s"),
    ("R-6.3", "M", "lint_p95_s"),
    ("R-6.3", "L", "lint_p95_s"),
    ("R-6.4", "M", "ci_check_10_p95_s"),
    ("R-6.4", "L", "ci_check_10_p95_s"),
    ("R-6.5", "M", "peak_rss_bytes"),
    ("R-6.6", "L", "peak_rss_bytes"),
    ("R-6.7", "M", "soak_rss_growth_bytes"),
    ("R-6.8", "L", "soak_rss_growth_bytes"),
    ("R-6.9", "M", "silent_degradations"),
    ("R-6.9", "L", "silent_degradations"),
    ("R-6.10", "M", "recall4_distractor"),
    ("R-6.10", "L", "recall4_distractor"),
    ("R-6.11", "M", "recall4_explicit_paths"),
    ("R-6.11", "L", "recall4_explicit_paths"),
)

_PHASE22_METRICS_BY_TIER: dict[str, frozenset[str]] = {
    tier: frozenset(metric for _r, t, metric in PHASE22_BUDGETS if t == tier)
    for tier in ("M", "L")
}

_MIN_THRESHOLDS = frozenset({
    "lint_clean",
    "recall4_explicit_paths",
    "recall4_embedded_paths",
    "recall4_exact_vocab",
    "recall4_distractor",
    "throughput_pr_per_h",
})


def load_and_validate_waivers(
    waivers_path: Path,
    *,
    project_root: Path,
) -> dict[str, dict[str, str]]:
    """Load and validate `--waivers-file` against accepted ADRs in `.brain-79/decisions/`."""
    if not waivers_path.is_file():
        raise WaiverError(f"Waivers file not found: {waivers_path}")
    try:
        raw = json.loads(waivers_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WaiverError(f"Invalid JSON in waivers file {waivers_path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise WaiverError("Waivers file must be a JSON object mapping wall_id -> {adr_path, status}")

    wiki_root = project_root / ".brain-79"
    validated: dict[str, dict[str, str]] = {}
    for wall_id, entry in raw.items():
        if not isinstance(entry, dict):
            raise WaiverError(f"Waiver entry for {wall_id!r} must be an object")
        adr_rel = str(entry.get("adr_path", "")).strip()
        status = str(entry.get("status", "")).strip().lower()
        if status != "accepted":
            raise WaiverError(f"Waiver for {wall_id!r} must have status 'accepted', got {status!r}")
        if not adr_rel.startswith("decisions/"):
            raise WaiverError(f"Waiver ADR path for {wall_id!r} must live under decisions/: {adr_rel!r}")
        adr_file = wiki_root / adr_rel
        if not adr_file.is_file():
            raise WaiverError(f"Waiver ADR for {wall_id!r} does not exist on disk: {adr_file}")
        adr_text = adr_file.read_text(encoding="utf-8")
        if not re.search(r"^status:\s*accepted\s*$", adr_text, re.MULTILINE):
            raise WaiverError(f"Waiver ADR {adr_rel!r} is not marked 'status: accepted' on disk")
        validated[str(wall_id)] = {"adr_path": adr_rel, "status": "accepted"}
    return validated


def _extract_tier_metrics(tier_data: dict[str, Any]) -> tuple[dict[str, float], set[str]]:
    """Extract comparable numeric metrics and unstable metric keys from one tier payload."""
    metrics: dict[str, float] = {}
    unstable: set[str] = set()
    hot = tier_data.get("hotpath", {})
    if isinstance(hot, dict):
        op_mapping = {
            "orient_task": "orient_p95_s",
            "context": "context_p95_s",
            "search_common_rg": "search_rg_p95_s",
            "lint_strict": "lint_p95_s",
            "ci_check_10": "ci_check_10_p95_s",
            "session_commit_standard": "session_commit_std_p95_s",
            "session_commit_verified": "session_commit_ver_p95_s",
        }
        max_rss: float | None = None
        degradations = 0
        for op_key, metric_key in op_mapping.items():
            op = hot.get(op_key)
            if isinstance(op, dict):
                if op.get("status") == "timeout":
                    unstable.add(metric_key)
                if op.get("unstable"):
                    unstable.add(metric_key)
                if "p95_s" in op:
                    metrics[metric_key] = float(op["p95_s"])
        for op in hot.values():
            if isinstance(op, dict):
                rss = op.get("peak_rss_bytes")
                if isinstance(rss, (int, float)):
                    max_rss = float(rss) if max_rss is None else max(max_rss, float(rss))
                degs = op.get("degradations")
                if isinstance(degs, list):
                    degradations += len(degs)
        if max_rss is not None:
            metrics["peak_rss_bytes"] = max_rss
        metrics["silent_degradations"] = float(degradations)

    soak = tier_data.get("soak", {})
    if isinstance(soak, dict) and isinstance(soak.get("rss_growth_bytes"), (int, float)):
        metrics["soak_rss_growth_bytes"] = float(soak["rss_growth_bytes"])

    fp = tier_data.get("footprint", {})
    if isinstance(fp, dict):
        if "orient_tokens" in fp:
            metrics["orient_tokens"] = float(fp["orient_tokens"])
        if "index_share" in fp:
            metrics["index_share"] = float(fp["index_share"])
        if "zero_inlining_cliff" in fp:
            metrics["zero_inlining_cliff"] = 1.0 if fp["zero_inlining_cliff"] else 0.0

    if "lint_clean" in tier_data:
        metrics["lint_clean"] = 1.0 if tier_data["lint_clean"] else 0.0

    ret = tier_data.get("retrieval", {})
    if isinstance(ret, dict):
        # Support both flat {class: ...} and {"context": {...}, "orient": {...}}
        raw_ctx = ret.get("context")
        ret_ctx: dict[str, Any] = raw_ctx if isinstance(raw_ctx, dict) else ret
        cls_map = {
            "explicit-paths": "recall4_explicit_paths",
            "embedded-paths": "recall4_embedded_paths",
            "exact-vocabulary": "recall4_exact_vocab",
            "distractor-heavy": "recall4_distractor",
        }
        for cls_name, m_key in cls_map.items():
            cls_data = ret_ctx.get(cls_name)
            if isinstance(cls_data, dict) and "recall_at_4" in cls_data:
                metrics[m_key] = float(cls_data["recall_at_4"])

    conc = tier_data.get("concurrency", {})
    if isinstance(conc, dict):
        # Support both single dict and {"squash_s1.1": ..., "squash_s0.0": ...}
        raw_primary = conc.get("squash_s1.1")
        conc_primary: dict[str, Any] = raw_primary if isinstance(raw_primary, dict) else conc
        raw_uniform = conc.get("squash_s0.0")
        conc_uniform: dict[str, Any] = raw_uniform if isinstance(raw_uniform, dict) else conc_primary
        if "sustainable_throughput_pr_per_h" in conc_primary:
            metrics["throughput_pr_per_h"] = float(conc_primary["sustainable_throughput_pr_per_h"])
        if "unresolved_index_or_lock_conflicts" in conc_primary:
            metrics["unresolved_index_or_lock_conflicts"] = float(
                conc_primary["unresolved_index_or_lock_conflicts"]
            )
        if "silent_drift_articles" in conc_primary:
            metrics["silent_drift_articles"] = float(conc_primary["silent_drift_articles"])
        if "re_verified_share" in conc_uniform:
            metrics["re_verified_share"] = float(conc_uniform["re_verified_share"])

    return metrics, unstable


def _evaluate_hypotheses(
    tiers: dict[str, Any],
    wall_map: list[dict[str, Any]],
) -> dict[str, dict[str, str]]:
    """Evaluate H-1 through H-8 as CONFIRMED, REFUTED, or INCONCLUSIVE (R-6.2)."""
    h: dict[str, dict[str, str]] = {}

    # H-1: strict lint fails above 126 articles (index_size_limit)
    l_fp = tiers.get("L", {}).get("footprint", {})
    l_clean = tiers.get("L", {}).get("lint_clean")
    if l_fp and l_fp.get("index_lines", 0) > 150 and l_clean is False:
        h["H-1"] = {
            "verdict": "CONFIRMED",
            "evidence": f"Tier L index_lines={l_fp.get('index_lines')} (> 150), lint_clean=False",
        }
    elif "L" in tiers and l_clean is True:
        h["H-1"] = {"verdict": "REFUTED", "evidence": "Tier L passed strict lint cleanly"}
    else:
        h["H-1"] = {"verdict": "INCONCLUSIVE", "evidence": "Tier L footprint/lint not measured"}

    # H-2: orient hits zero-inlining cliff / 64k char limit
    cliff_tiers = [
        t for t, td in tiers.items() if td.get("footprint", {}).get("zero_inlining_cliff")
    ]
    if cliff_tiers:
        h["H-2"] = {
            "verdict": "CONFIRMED",
            "evidence": f"Zero-inlining cliff observed at tiers: {', '.join(cliff_tiers)}",
        }
    elif any("footprint" in td for td in tiers.values()):
        h["H-2"] = {"verdict": "REFUTED", "evidence": "No zero-inlining cliff observed"}
    else:
        h["H-2"] = {"verdict": "INCONCLUSIVE", "evidence": "Footprint not measured"}

    # H-3: ci-check scales with repo size rather than diff size
    l_ci = tiers.get("L", {}).get("hotpath", {}).get("ci_check_10", {})
    if l_ci and l_ci.get("p95_s", 0.0) > 30.0:
        h["H-3"] = {
            "verdict": "CONFIRMED",
            "evidence": f"Tier L ci-check 10-file p95={l_ci.get('p95_s')}s (> 30s)",
        }
    elif l_ci:
        h["H-3"] = {"verdict": "REFUTED", "evidence": f"Tier L ci-check p95={l_ci.get('p95_s')}s"}
    else:
        h["H-3"] = {"verdict": "INCONCLUSIVE", "evidence": "Tier L ci-check not measured"}

    # H-4: drift recomputation dominates at 50k+ files
    p_files_lint = tiers.get("P_files", {}).get("hotpath", {}).get("lint_strict", {})
    if p_files_lint and p_files_lint.get("p50_s", 0.0) > 10.0:
        h["H-4"] = {
            "verdict": "CONFIRMED",
            "evidence": f"P_files lint p50={p_files_lint.get('p50_s')}s at 50k files",
        }
    elif p_files_lint:
        h["H-4"] = {"verdict": "REFUTED", "evidence": f"P_files lint p50={p_files_lint.get('p50_s')}s"}
    else:
        h["H-4"] = {"verdict": "INCONCLUSIVE", "evidence": "P_files probe not measured"}

    # H-5: lexical recall degrades as distractors grow
    m_raw_ret = tiers.get("M", {}).get("retrieval", {})
    m_ret = m_raw_ret.get("context", m_raw_ret) if isinstance(m_raw_ret.get("context"), dict) else m_raw_ret
    l_raw_ret = tiers.get("L", {}).get("retrieval", {})
    l_ret = l_raw_ret.get("context", l_raw_ret) if isinstance(l_raw_ret.get("context"), dict) else l_raw_ret
    m_dist = m_ret.get("distractor-heavy", {}) if isinstance(m_ret, dict) else {}
    l_dist = l_ret.get("distractor-heavy", {}) if isinstance(l_ret, dict) else {}
    l_distractor_floor = _TIER_BUDGETS["L"]["recall4_distractor"][0]
    if l_dist and l_dist.get("recall_at_4", 1.0) < l_distractor_floor:
        h["H-5"] = {
            "verdict": "CONFIRMED",
            "evidence": f"Tier L distractor-heavy recall@4={l_dist.get('recall_at_4')} (< {l_distractor_floor:.2f})",
        }
    elif m_dist:
        h["H-5"] = {
            "verdict": "REFUTED",
            "evidence": f"Tier M distractor-heavy recall@4={m_dist.get('recall_at_4')}",
        }
    else:
        h["H-5"] = {"verdict": "INCONCLUSIVE", "evidence": "Retrieval not measured at M/L"}

    # H-6: global INDEX.md / drift.lock contention
    m_raw_conc = tiers.get("M", {}).get("concurrency", {})
    m_conc_p = m_raw_conc.get("squash_s1.1", m_raw_conc) if isinstance(m_raw_conc.get("squash_s1.1"), dict) else m_raw_conc
    m_conc_u = m_raw_conc.get("squash_s0.0", m_conc_p) if isinstance(m_raw_conc.get("squash_s0.0"), dict) else m_conc_p
    if m_conc_p and (
        m_conc_p.get("unresolved_index_or_lock_conflicts", 0) > 0
        or m_conc_u.get("re_verified_share", 0.0) > 0.05
    ):
        h["H-6"] = {
            "verdict": "CONFIRMED",
            "evidence": (
                f"Tier M concurrency unresolved={m_conc_p.get('unresolved_index_or_lock_conflicts', 0)}, "
                f"re_verified_share={m_conc_u.get('re_verified_share')}"
            ),
        }
    elif m_conc_p:
        h["H-6"] = {"verdict": "REFUTED", "evidence": "Tier M concurrency within contention bounds"}
    else:
        h["H-6"] = {"verdict": "INCONCLUSIVE", "evidence": "Tier M concurrency not measured"}

    # H-7: granular wiki article conflict rate <= source-file conflict rate
    conc_any: dict[str, Any] | None = None
    for td in tiers.values():
        c_raw = td.get("concurrency")
        if isinstance(c_raw, dict):
            c_sub = c_raw.get("squash_s1.1", c_raw) if isinstance(c_raw.get("squash_s1.1"), dict) else c_raw
            if isinstance(c_sub, dict) and isinstance(c_sub.get("conflicts_by_file"), dict):
                conc_any = c_sub
                break
    if conc_any is not None:
        cbf = conc_any["conflicts_by_file"]
        md_c = int(cbf.get("markdown", 0))
        src_c = int(cbf.get("source", 0))
        h["H-7"] = {
            "verdict": "CONFIRMED" if md_c <= src_c else "REFUTED",
            "evidence": f"markdown_conflicts={md_c} vs source_conflicts={src_c}",
        }
    else:
        h["H-7"] = {"verdict": "INCONCLUSIVE", "evidence": "Concurrency conflict breakdown missing"}

    # H-8: silent engine timeouts
    deg_walls = [w for w in wall_map if w["metric"] == "silent_degradations"]
    if deg_walls:
        h["H-8"] = {
            "verdict": "CONFIRMED",
            "evidence": f"Silent timeout degradations detected at {deg_walls[0]['first_tier']}",
        }
    elif any("hotpath" in td for td in tiers.values()):
        h["H-8"] = {"verdict": "REFUTED", "evidence": "Zero silent engine-timeout degradations observed"}
    else:
        h["H-8"] = {"verdict": "INCONCLUSIVE", "evidence": "Hotpath not measured"}

    return h


def _compute_scaling_exponents(tiers: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Compute decoupled article-count and file-count log-log exponents (R-2.6)."""
    exponents: dict[str, dict[str, float]] = {"article_count": {}, "file_count": {}}
    article_probe_tiers = ("S", "P_articles", "L", "XL")
    file_probe_tiers = ("S", "P_files", "L", "XL")

    for op_key in ("orient_task", "context", "lint_strict"):
        art_xs: list[float] = []
        art_ys: list[float] = []
        for t in article_probe_tiers:
            td = tiers.get(t)
            if not isinstance(td, dict):
                continue
            p50 = td.get("hotpath", {}).get(op_key, {}).get("p50_s")
            arts = td.get("articles")
            if isinstance(p50, (int, float)) and p50 > 0 and isinstance(arts, (int, float)) and arts > 0:
                art_xs.append(float(arts))
                art_ys.append(float(p50))
        if len(art_xs) >= 2 and len(set(art_xs)) >= 2:
            exponents["article_count"][op_key] = round(fit_log_log_exponent(art_xs, art_ys), 4)

        file_xs: list[float] = []
        file_ys: list[float] = []
        for t in file_probe_tiers:
            td = tiers.get(t)
            if not isinstance(td, dict):
                continue
            p50 = td.get("hotpath", {}).get(op_key, {}).get("p50_s")
            files = td.get("source_files")
            if isinstance(p50, (int, float)) and p50 > 0 and isinstance(files, (int, float)) and files > 0:
                file_xs.append(float(files))
                file_ys.append(float(p50))
        if len(file_xs) >= 2 and len(set(file_xs)) >= 2:
            exponents["file_count"][op_key] = round(fit_log_log_exponent(file_xs, file_ys), 4)

    return exponents


def evaluate_results(
    results: dict[str, Any],
    *,
    waivers: dict[str, dict[str, str]] | None = None,
    project_root: Path | None = None,
    phase22_budget_gating: bool = False,
) -> dict[str, Any]:
    """Evaluate budgets, H-1..H-8 hypotheses, wall map, and Phase 20 PyPI gate (R-6.1..R-6.4).

    With ``phase22_budget_gating=True`` (SPEC-202612 Capability 6), gating tiers are
    ``M``/``L`` scoped to the eleven R-6.1..R-6.11 budgets only, and the concurrency
    metrics in ``NON_MEASURED_CONCURRENCY_METRICS`` are ``NON_GATING`` verdicts.
    The default preserves the legacy ``S``/``M`` gating and PyPI-gate semantics.
    """
    if results.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported results schema_version {results.get('schema_version')!r}"
        )

    waiver_map = waivers or {}
    tiers = results.get("tiers", {})
    verdicts: dict[str, dict[str, dict[str, Any]]] = {}
    wall_map: list[dict[str, Any]] = []
    seen_walls: set[str] = set()

    for tier_name in ("S", "M", "L"):
        tier_data = tiers.get(tier_name)
        is_gating_tier = (
            tier_name in {"M", "L"} if phase22_budget_gating else tier_name in {"S", "M"}
        )
        if not isinstance(tier_data, dict):
            if is_gating_tier:
                # Fail closed: missing gating tier marks all its required budgets as MISSING
                verdicts[tier_name] = {}
                for m_key, (budget_val, rem_phase, req_fmt) in _TIER_BUDGETS[tier_name].items():
                    if phase22_budget_gating and m_key in NON_MEASURED_CONCURRENCY_METRICS:
                        status = "NON_GATING"
                    elif phase22_budget_gating and m_key not in _PHASE22_METRICS_BY_TIER[tier_name]:
                        continue
                    else:
                        status = "MISSING"
                    verdicts[tier_name][m_key] = {
                        "status": status,
                        "observed": None,
                        "budget": budget_val,
                        "remediation_phase": rem_phase,
                        "requires_format_change": req_fmt,
                        "waived_by": None,
                    }
            continue

        metrics, unstable_set = _extract_tier_metrics(tier_data)
        tier_budgets = _TIER_BUDGETS[tier_name]
        tier_verdicts: dict[str, dict[str, Any]] = {}

        for m_key, (budget_val, rem_phase, req_fmt) in tier_budgets.items():
            if phase22_budget_gating and m_key in NON_MEASURED_CONCURRENCY_METRICS:
                tier_verdicts[m_key] = {
                    "status": "NON_GATING",
                    "observed": metrics.get(m_key),
                    "budget": budget_val,
                    "remediation_phase": rem_phase,
                    "requires_format_change": req_fmt,
                    "waived_by": None,
                }
                continue
            if m_key not in metrics:
                if is_gating_tier and not (
                    phase22_budget_gating
                    and m_key not in _PHASE22_METRICS_BY_TIER.get(tier_name, frozenset())
                ):
                    tier_verdicts[m_key] = {
                        "status": "MISSING",
                        "observed": None,
                        "budget": budget_val,
                        "remediation_phase": rem_phase,
                        "requires_format_change": req_fmt,
                        "waived_by": None,
                    }
                continue
            observed = metrics[m_key]
            if m_key in unstable_set:
                status = "UNSTABLE"
            elif m_key in _MIN_THRESHOLDS:
                status = "PASS" if observed >= budget_val else "BREACH"
            else:
                status = "PASS" if observed <= budget_val else "BREACH"

            wall_id = f"{tier_name}:{m_key}"
            # Waivers apply strictly to format-requiring BREACH walls (never UNSTABLE or non-format)
            waived_info = (
                waiver_map.get(wall_id)
                if (req_fmt and status == "BREACH")
                else None
            )
            tier_verdicts[m_key] = {
                "status": status,
                "observed": observed,
                "budget": budget_val,
                "remediation_phase": rem_phase,
                "requires_format_change": req_fmt,
                "waived_by": waived_info["adr_path"] if waived_info else None,
            }

            if status in {"BREACH", "UNSTABLE"} and m_key not in seen_walls:
                seen_walls.add(m_key)
                wall_map.append({
                    "wall_id": wall_id,
                    "metric": m_key,
                    "first_tier": tier_name,
                    "observed": observed,
                    "budget": budget_val,
                    "status": status,
                    "remediation_phase": rem_phase,
                    "requires_format_change": req_fmt,
                    "waived_by": waived_info["adr_path"] if waived_info else None,
                })

        verdicts[tier_name] = tier_verdicts

    hypotheses = _evaluate_hypotheses(tiers, wall_map)
    scaling_exponents = _compute_scaling_exponents(tiers)

    # R-6.4 PyPI gate:
    # OPEN only if every S and M budget is PASS (no BREACH/UNSTABLE/MISSING)
    # AND every format-requiring wall at S-L is remediated or waived.
    s_m_blocking = False
    for gating_tier in ("S", "M"):
        tier_v = verdicts.get(gating_tier, {})
        if not tier_v:
            s_m_blocking = True
            break
        for v in tier_v.values():
            if v["status"] not in {"PASS", "NON_GATING"}:
                s_m_blocking = True
                break

    format_blocking = False
    for tier_name in ("S", "M", "L"):
        for v in verdicts.get(tier_name, {}).values():
            if (
                v["status"] not in {"PASS", "NON_GATING"}
                and v["requires_format_change"]
                and not v.get("waived_by")
            ):
                format_blocking = True

    phase22_budget_verdicts: list[dict[str, Any]] = []
    for r_id, tier_name, m_key in PHASE22_BUDGETS:
        verdict = verdicts.get(tier_name, {}).get(m_key)
        budget_val = _TIER_BUDGETS[tier_name][m_key][0]
        phase22_budget_verdicts.append({
            "r_id": r_id,
            "tier": tier_name,
            "metric": m_key,
            "status": verdict["status"] if verdict else "MISSING",
            "observed": verdict.get("observed") if verdict else None,
            "budget": budget_val,
        })
    phase22_gating = {
        "passed": all(b["status"] == "PASS" for b in phase22_budget_verdicts),
        "budgets": phase22_budget_verdicts,
        "non_gating_metrics": sorted(NON_MEASURED_CONCURRENCY_METRICS),
    }

    pypi_gate = "BLOCKED" if (s_m_blocking or format_blocking) else "OPEN"

    return {
        "schema_version": SCHEMA_VERSION,
        "verdicts": verdicts,
        "hypotheses": hypotheses,
        "wall_map": wall_map,
        "scaling_exponents": scaling_exponents,
        "pypi_gate": pypi_gate,
        "phase22_gating": phase22_gating,
    }


def render_markdown_report(
    results: dict[str, Any],
    evaluation: dict[str, Any],
) -> str:
    """Render a clean, sentence-case Markdown summary report (R-6.5)."""
    env = results.get("environment", {})
    lines: list[str] = [
        "# Scale stress test report",
        "",
        f"- **PyPI gate status**: `{evaluation.get('pypi_gate', 'UNKNOWN')}`",
        f"- **Schema version**: `{results.get('schema_version', SCHEMA_VERSION)}`",
        f"- **Seed / fixed date**: `{env.get('seed')}` / `{env.get('fixed_date')}`",
        f"- **Host**: `{env.get('os_name')} {env.get('machine')} ({env.get('cpu_count')} CPUs)`",
        f"- **Versions**: `brain79={env.get('brain79_version')}`, `git={env.get('git_version')}`, `rg={env.get('rg_version')}`",
        "",
        "## Wall map",
        "",
        "| Wall ID | First tier | Observed | Budget | Status | Phase | Format change | Waiver |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for w in evaluation.get("wall_map", []):
        lines.append(
            f"| `{w['wall_id']}` | `{w['first_tier']}` | `{w['observed']}` | `{w['budget']}` | "
            f"`{w['status']}` | {w['remediation_phase']} | `{w['requires_format_change']}` | "
            f"`{w.get('waived_by') or '—'}` |"
        )
    if not evaluation.get("wall_map"):
        lines.append("| — | — | — | — | `PASS` | — | `false` | — |")

    lines.extend([
        "",
        "## Hypotheses (H-1 to H-8)",
        "",
        "| ID | Verdict | Evidence |",
        "|---|---|---|",
    ])
    for hid in sorted(evaluation.get("hypotheses", {}).keys()):
        h = evaluation["hypotheses"][hid]
        lines.append(f"| `{hid}` | `{h['verdict']}` | {h['evidence']} |")

    lines.append("")
    return "\n".join(lines)
