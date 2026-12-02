"""Shared dataclasses and manifest schemas for the SPEC-018 scale benchmark."""

from __future__ import annotations

import json
import os
import shutil
import stat
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def rmtree_force(path: Path) -> None:
    """Remove a directory tree, clearing read-only attributes (e.g., Windows .git/objects)."""
    if not path.exists():
        return

    def _handle_readonly(func: Callable[..., Any], target: str, exc_info: object) -> None:
        _ = exc_info
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass

    shutil.rmtree(path, onerror=_handle_readonly)


@dataclass(frozen=True)
class TierSpec:
    """Configuration for one synthetic scale tier."""

    name: str
    articles: int
    source_files: int
    git_commits: int
    adrs: int
    role: str
    lint_allowlist: frozenset[str] = field(default_factory=frozenset)
    index_max_lines_override: int | None = None
    min_drift_lock_commits: int = 0


@dataclass(frozen=True)
class ArticleMeta:
    """Ground-truth metadata for a generated wiki article."""

    path: str
    doc_type: str
    applies_to: tuple[str, ...]
    topic_vocabulary: tuple[str, ...]
    boilerplate_rate: float
    umbrella_parents: tuple[str, ...]
    linked_adrs: tuple[str, ...]


@dataclass(frozen=True)
class GroundTruthManifest:
    """Ground-truth mapping emitted by the workload generator."""

    tier: str
    seed: int
    fixed_date: str
    file_to_article: dict[str, str]
    articles: dict[str, ArticleMeta]
    adrs: tuple[str, ...]
    max_umbrella_depth: int
    diamond_merge_count: int
    drift_lock_commits: int

    def to_dict(self) -> dict[str, object]:
        """Serialize the manifest to a JSON-compatible dictionary."""
        return {
            "tier": self.tier,
            "seed": self.seed,
            "fixed_date": self.fixed_date,
            "file_to_article": dict(self.file_to_article),
            "articles": {k: asdict(v) for k, v in self.articles.items()},
            "adrs": list(self.adrs),
            "max_umbrella_depth": self.max_umbrella_depth,
            "diamond_merge_count": self.diamond_merge_count,
            "drift_lock_commits": self.drift_lock_commits,
        }

    def write_json(self, path: Path) -> None:
        """Write the manifest as deterministic LF-normalized JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.to_dict(), indent=2, sort_keys=True) + "\n"
        path.write_bytes(payload.encode("utf-8"))


@dataclass
class GeneratedWorkload:
    """Handle to a generated isolated repository and its ground-truth manifest."""

    tier: TierSpec
    workspace_dir: Path
    repo_dir: Path
    manifest_path: Path
    ground_truth: GroundTruthManifest
    sha256_manifest: dict[str, str]
    allowlisted_lint_issues: list[dict[str, object]] = field(default_factory=list)
    owns_workspace: bool = False

    def cleanup(self) -> None:
        """Remove the workspace directory if owned or explicitly requested."""
        rmtree_force(self.workspace_dir)
