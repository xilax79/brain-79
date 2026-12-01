"""Scale stress test and performance envelope benchmark package (SPEC-018)."""

from benchmarks.scale.generator import (
    GeneratorDefectError,
    compute_tracked_sha256_manifest,
    generate_workload,
)
from benchmarks.scale.models import (
    ArticleMeta,
    GeneratedWorkload,
    GroundTruthManifest,
    TierSpec,
)
from benchmarks.scale.tiers import SCALE_TIERS, get_tier_spec

__all__ = [
    "ArticleMeta",
    "GeneratedWorkload",
    "GeneratorDefectError",
    "GroundTruthManifest",
    "SCALE_TIERS",
    "TierSpec",
    "compute_tracked_sha256_manifest",
    "generate_workload",
    "get_tier_spec",
]
