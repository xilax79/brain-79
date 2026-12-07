"""Context footprint and silent engine-timeout degradation detectors (SPEC-018 R-2.9, R-3.1, R-3.2)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

_INLINED_ARTICLE_RE = re.compile(r"^### === Article:\s*(.+?)\s*===$", re.MULTILINE)
_MANIFEST_HEADER_RE = re.compile(r"Mandatory Reading Manifest")
_MANIFEST_ENTRY_RE = re.compile(r"^- \*\*`([^`]+)`\*\*:", re.MULTILINE)


@dataclass(frozen=True)
class DegradationBreach:
    """Silent engine-timeout degradation detected in command output (R-2.9)."""

    operation: str
    reason: str
    evidence: str


@dataclass(frozen=True)
class ParsedOrient:
    """Parsed structural metrics from a `brain79 orient` invocation."""

    inlined_articles: int
    manifest_articles: int
    truncated: bool
    zero_inlining_cliff: bool
    ranked_paths: tuple[str, ...]


@dataclass(frozen=True)
class ContextFootprint:
    """Context footprint metrics for a tier (R-3.1, R-3.2)."""

    orient_chars: int
    orient_tokens: int
    index_lines: int
    index_bytes: int
    index_tokens: int
    index_share: float
    inlined_articles: int
    manifest_articles: int
    truncated: bool
    zero_inlining_cliff: bool
    projected_articles_at_150_lines: int
    projected_articles_at_500_lines: int


class SilentDegradationDetector:
    """Detects silent internal timeouts and degraded fallbacks (R-2.9, H-8)."""

    def check_lint_output(self, stdout: str) -> DegradationBreach | None:
        """Check `brain79 lint` JSON or text output for `timeout_reached`."""
        stripped = stdout.strip()
        if not stripped:
            return None
        try:
            payload = json.loads(stripped)
            if isinstance(payload, dict) and payload.get("timeout_reached") is True:
                return DegradationBreach(
                    operation="lint",
                    reason="timeout_reached",
                    evidence="lint JSON reported timeout_reached=true",
                )
        except json.JSONDecodeError:
            pass
        if "timeout_reached: true" in stripped.lower() or "timeout reached" in stripped.lower():
            return DegradationBreach(
                operation="lint",
                reason="timeout_reached",
                evidence="lint text output reported timeout_reached",
            )
        return None

    def check_orient_output(
        self,
        stdout: str,
        *,
        expected_fresh_handoff: bool = True,
    ) -> DegradationBreach | None:
        """Check `brain79 orient` output for fresh-handoff degradation (`code_digest == unknown`)."""
        if not expected_fresh_handoff:
            return None
        lower = stdout.lower()
        if (
            "unable to compute workspace digest" in lower
            or "code changed: unknown" in lower
            or "code_digest: unknown" in lower
            or 'code_digest == "unknown"' in lower
        ):
            return DegradationBreach(
                operation="orient",
                reason="handoff_unverified_code_digest_unknown",
                evidence="orient degraded known-fresh handoff (workspace digest unknown)",
            )
        if ("stale handoff" in lower or "status: unverified" in lower) and "handoff" in lower:
            return DegradationBreach(
                operation="orient",
                reason="handoff_unverified",
                evidence="orient degraded known-fresh handoff to stale/unverified",
            )
        return None

    def check_session_commit_output(self, output: str) -> DegradationBreach | None:
        """Check `brain79 session-commit` output for `git_status_verification_failed`."""
        if "git_status_verification_failed" in output:
            return DegradationBreach(
                operation="session-commit",
                reason="git_status_verification_failed",
                evidence="session-commit failed with git_status_verification_failed",
            )
        return None


def parse_orient_output(orient_stdout: str) -> ParsedOrient:
    """Extract ordered ranked article paths, inlined count, and cliff status from `orient`."""
    inlined = _INLINED_ARTICLE_RE.findall(orient_stdout)
    manifest_match = _MANIFEST_HEADER_RE.search(orient_stdout)
    truncated = manifest_match is not None

    manifest_entries: list[str] = []
    if manifest_match is not None:
        tail = orient_stdout[manifest_match.end() :]
        # Stop before Unread active articles if present
        unread_idx = tail.find("## ")
        section_text = tail[:unread_idx] if unread_idx != -1 else tail
        manifest_entries = _MANIFEST_ENTRY_RE.findall(section_text)

    excluded = {"INDEX.md", "SCHEMA.md"}
    ranked = [p for p in (*inlined, *manifest_entries) if p not in excluded]
    zero_cliff = len(inlined) == 0 and (len(manifest_entries) > 0 or truncated)
    return ParsedOrient(
        inlined_articles=len(inlined),
        manifest_articles=len(manifest_entries),
        truncated=truncated,
        zero_inlining_cliff=zero_cliff,
        ranked_paths=tuple(ranked),
    )


def collect_context_footprint(
    *,
    repo_dir: Path,
    task: str,
    paths: tuple[str, ...] = (),
    article_count: int | None = None,
) -> ContextFootprint:
    """Run `brain79 orient` and `brain79 stats --format json` to measure context footprint."""
    repo_dir = repo_dir.resolve()
    orient_cmd = [
        sys.executable,
        "-m",
        "brain79",
        "--project-root",
        str(repo_dir),
        "orient",
        "--task",
        task,
    ]
    if paths:
        orient_cmd.extend(["--paths", *paths])
    utf8_env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    orient_proc = subprocess.run(
        orient_cmd,
        cwd=repo_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=utf8_env,
    )
    if orient_proc.returncode != 0:
        raise RuntimeError(
            f"brain79 orient failed: {orient_proc.stderr.strip() or orient_proc.stdout.strip()}"
        )

    orient_text = orient_proc.stdout
    orient_chars = len(orient_text)
    orient_tokens = (orient_chars + 3) // 4
    parsed = parse_orient_output(orient_text)

    stats_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "brain79",
            "--project-root",
            str(repo_dir),
            "stats",
            "--format",
            "json",
        ],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=utf8_env,
    )
    if stats_proc.returncode != 0:
        raise RuntimeError(
            f"brain79 stats failed: {stats_proc.stderr.strip() or stats_proc.stdout.strip()}"
        )
    stats_data = json.loads(stats_proc.stdout)
    wiki_stats = stats_data.get("wiki", {})
    index_lines = int(wiki_stats.get("index_lines", 0))
    index_bytes = int(wiki_stats.get("index_bytes", 0))
    index_chars = int(wiki_stats.get("index_chars", index_bytes))
    index_tokens = int(wiki_stats.get("index_estimated_tokens", (index_chars + 3) // 4))
    total_articles = int(article_count or wiki_stats.get("total_articles", 1))

    index_share = (index_chars / orient_chars) if orient_chars > 0 else 0.0

    # Linear overhead model: index_lines = overhead + lines_per_article * articles
    # Default 6-section overhead is ~24 lines; 1 line per article.
    overhead = max(0, index_lines - total_articles)
    lines_per_article = max(1.0, (index_lines - overhead) / max(1, total_articles))
    proj_150 = max(0, int((150 - overhead) / lines_per_article))
    proj_500 = max(0, int((500 - overhead) / lines_per_article))

    return ContextFootprint(
        orient_chars=orient_chars,
        orient_tokens=orient_tokens,
        index_lines=index_lines,
        index_bytes=index_bytes,
        index_tokens=index_tokens,
        index_share=round(index_share, 4),
        inlined_articles=parsed.inlined_articles,
        manifest_articles=parsed.manifest_articles,
        truncated=parsed.truncated,
        zero_inlining_cliff=parsed.zero_inlining_cliff,
        projected_articles_at_150_lines=proj_150,
        projected_articles_at_500_lines=proj_500,
    )
