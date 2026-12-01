"""Scale tier definitions and calibration constants for SPEC-018."""

from __future__ import annotations

from benchmarks.scale.models import TierSpec

SCALE_TIERS: dict[str, TierSpec] = {
    "XS": TierSpec(
        name="XS",
        articles=10,
        source_files=100,
        git_commits=20,
        adrs=2,
        role="Offline unit tests only (< 30 s)",
        lint_allowlist=frozenset(),
        index_max_lines_override=None,
        min_drift_lock_commits=2,
    ),
    "S": TierSpec(
        name="S",
        articles=50,
        source_files=1_000,
        git_commits=200,
        adrs=10,
        role="Release-gating: typical repository today",
        lint_allowlist=frozenset(),
        index_max_lines_override=None,
        min_drift_lock_commits=50,
    ),
    "M": TierSpec(
        name="M",
        articles=120,
        source_files=10_000,
        git_commits=1_000,
        adrs=25,
        role="Release-gating: largest tier below the 126-article default INDEX.md cap",
        lint_allowlist=frozenset(),
        index_max_lines_override=None,
        min_drift_lock_commits=50,
    ),
    "L": TierSpec(
        name="L",
        articles=500,
        source_files=50_000,
        git_commits=2_000,
        adrs=80,
        role="Release-gating after Phase 19; expected to breach on current code",
        lint_allowlist=frozenset({"index_size_limit"}),
        index_max_lines_override=500,
        min_drift_lock_commits=50,
    ),
    "XL": TierSpec(
        name="XL",
        articles=2_000,
        source_files=100_000,
        git_commits=5_000,
        adrs=250,
        role="Exploratory: non-gating, locates the next wall",
        lint_allowlist=frozenset({"index_size_limit"}),
        index_max_lines_override=500,
        min_drift_lock_commits=50,
    ),
    "P_files": TierSpec(
        name="P_files",
        articles=50,
        source_files=50_000,
        git_commits=500,
        adrs=10,
        role="Orthogonal probe: isolates source-file scaling",
        lint_allowlist=frozenset(),
        index_max_lines_override=None,
        min_drift_lock_commits=50,
    ),
    "P_articles": TierSpec(
        name="P_articles",
        articles=500,
        source_files=1_000,
        git_commits=500,
        adrs=80,
        role="Orthogonal probe: isolates article-count scaling",
        lint_allowlist=frozenset({"index_size_limit"}),
        index_max_lines_override=500,
        min_drift_lock_commits=50,
    ),
}

# Zipfian cross-cutting boilerplate vocabulary shared across modules and articles
ZIPFIAN_SHARED_TERMS: tuple[str, ...] = (
    "telemetry",
    "idempotent",
    "checkpoint",
    "dispatcher",
    "reconcile",
    "snapshot",
    "backpressure",
    "quorum",
    "watermark",
    "serialization",
    "attestation",
    "canonical",
)

# Domain-specific vocabulary pools used for deterministic topic assignment
DOMAIN_VOCABULARY: tuple[str, ...] = (
    "ledger",
    "settlement",
    "clearing",
    "custody",
    "escrow",
    "invoice",
    "payroll",
    "treasury",
    "liquidity",
    "margin",
    "collateral",
    "audit",
    "compliance",
    "fraud",
    "kyc",
    "sanctions",
    "routing",
    "gateway",
    "webhook",
    "scheduler",
    "compaction",
    "sharding",
    "replication",
    "partition",
    "consensus",
    "encryption",
    "keystore",
    "rotation",
    "session",
    "tokenization",
    "throttle",
    "circuit",
    "fallback",
    "observability",
    "metrics",
    "tracing",
    "alerting",
    "retention",
    "archival",
    "migration",
)


def get_tier_spec(name: str) -> TierSpec:
    """Return the TierSpec for the given tier name or raise ValueError."""
    if name not in SCALE_TIERS:
        valid = ", ".join(SCALE_TIERS)
        raise ValueError(f"Unknown scale tier {name!r}. Valid tiers: {valid}")
    return SCALE_TIERS[name]
