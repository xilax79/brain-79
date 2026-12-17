"""Phase 22 S2 tests: single-pass lint snapshot (AC-5)."""

from __future__ import annotations

from collections import Counter
from datetime import date
import os
from pathlib import Path
import subprocess
from typing import Any
from unittest.mock import patch

from brain79.config import project_context
from brain79.core.frontmatter import parse_frontmatter as _real_parse_frontmatter
from brain79.core.init_project import init_project
from brain79.core.lint_organizational import lint_organizational
from brain79.core.navigation import regenerate_index_navigation
from conftest import strip_seeded_foundational_articles


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def build_snapshot_wiki(repo: Path) -> Path:
    """Wiki with 20 valid articles plus one error-severity article lacking frontmatter."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "auth.py").write_text("def login() -> bool:\n    return True\n", encoding="utf-8")
    (repo / "src" / "other.py").write_text("def other() -> int:\n    return 1\n", encoding="utf-8")
    (repo / "src" / "stale.py").write_text("def stale() -> int:\n    return 1\n", encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    today = date.today().isoformat()
    with project_context(repo, w_root):
        for i in range(1, 21):
            target = "src/auth.py" if i % 2 == 0 else "src/other.py"
            body = (
                "---\n"
                "type: feature\n"
                f"summary: snapshot feature number {i} governance\n"
                "status: shipped\n"
                "version: 0.1.0\n"
                "applies_to:\n"
                f"  - {target}\n"
                f"last_updated: {today}\n"
                "---\n\n"
                f"# Feature {i}\n\n"
                "## Overview\n\n"
                f"Snapshot fixture article {i}.\n\n"
                "[← Back to Index](../INDEX.md)\n"
            )
            path = w_root / "features" / f"f{i:02d}.md"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
        (w_root / "features" / "bad.md").write_text(
            "# Bad article\n\nNo frontmatter here; this is the error fixture.\n",
            encoding="utf-8",
        )
        # Deterministic documentation-drift fixture: fixed past last_updated
        # plus a post-commit content change with a fixed future mtime, so the
        # timestamp-fallback drift fires regardless of the run date.
        (w_root / "features" / "stale.md").write_text(
            "---\n"
            "type: feature\n"
            "summary: stale snapshot governance\n"
            "status: shipped\n"
            "version: 0.1.0\n"
            "applies_to:\n"
            "  - src/stale.py\n"
            "last_updated: 2026-11-24\n"
            "---\n\n"
            "# Stale\n\n"
            "## Overview\n\n"
            "Stale timestamp-drift fixture.\n\n"
            "[← Back to Index](../INDEX.md)\n",
            encoding="utf-8",
        )
        regenerate_index_navigation(w_root, rebuild=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "snapshot fixture wiki")
    (repo / "src" / "stale.py").write_text("def stale() -> int:\n    return 2\n", encoding="utf-8")
    future_ts = 1893456000  # 2030-01-01
    os.utime(repo / "src" / "stale.py", (future_ts, future_ts))
    return w_root


# (rule, path, severity, line) multiset captured from REF code (5834c78-era
# lint_organizational) on build_snapshot_wiki before S2 implementation edits.
# Articles use last_updated=today so the timestamp-fallback documentation-drift
# entries (file commit date > article date) never fire in any environment;
# the oracle is therefore path- and clock-independent. (An earlier capture
# under an unresolved /var symlink tmp path silently suppressed those entries;
# the deterministic fixture date removes that capture artifact.)
# The features/stale.md documentation_drift_suspected entry is likewise
# deterministic (fixed past last_updated + fixed future mtime dirty file).
EXPECTED_ISSUES: list[tuple[str, str, str, int | None]] = [
    ('architectural_decision_deficit', 'decisions', 'info', None),
    ('documentation_drift_suspected', 'features/stale.md', 'info', None),
    ('frontmatter_missing', 'features/bad.md', 'error', 1),
    ('missing_foundational_article', 'architecture', 'info', None),
    ('missing_foundational_article', 'product', 'info', None),
    ('shared_target_in_leaf_article', 'features/f01.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f02.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f03.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f04.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f05.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f06.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f07.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f08.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f09.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f10.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f11.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f12.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f13.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f14.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f15.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f16.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f17.md', 'info', None),
    ('shared_target_in_leaf_article', 'features/f18.md', 'info', None),
]


def test_lint_organizational_single_parse_per_article(tmp_path: Path) -> None:
    """AC-5: each candidate .md parsed at most once; issue list equals the REF oracle."""
    repo = tmp_path / "repo"
    w_root = build_snapshot_wiki(repo)

    content_to_rel: dict[str, str] = {}
    for md_file in sorted(w_root.rglob("*.md")):
        if "_raw" in md_file.parts or ".locks" in md_file.parts:
            continue
        content_to_rel[md_file.read_text(encoding="utf-8").replace("\r\n", "\n")] = (
            md_file.relative_to(w_root).as_posix()
        )

    counts: Counter[str] = Counter()

    def counting(content: str, *args: Any, **kwargs: Any) -> Any:
        rel = content_to_rel.get(content, "<unknown>")
        counts[rel] += 1
        return _real_parse_frontmatter(content, *args, **kwargs)

    with (
        patch("brain79.core.lint_organizational.parse_frontmatter", side_effect=counting),
        patch("brain79.core.drift.parse_frontmatter", side_effect=counting),
    ):
        with project_context(repo, w_root):
            issues = lint_organizational(w_root)

    assert counts, "parse_frontmatter was never called"
    assert "<unknown>" not in counts
    over_parsed = {rel: n for rel, n in counts.items() if n > 1}
    assert not over_parsed, f"articles parsed more than once: {over_parsed}"

    actual = sorted((i.rule, i.path, i.severity, i.line) for i in issues)
    expected = sorted(EXPECTED_ISSUES)
    assert actual == expected
    assert any(
        rule == "frontmatter_missing" and path == "features/bad.md" and severity == "error"
        for rule, path, severity, _line in actual
    )


def test_lint_ignores_wiki_cache_articles(tmp_path: Path) -> None:
    """Q-1: planted .brain-79/.cache articles produce no lint issues and no
    INDEX-sync counting, while a real bad article still errors (control)."""
    repo = tmp_path / "repo"
    w_root = build_snapshot_wiki(repo)
    cache_dir = w_root / ".cache"
    (cache_dir / "sub").mkdir(parents=True, exist_ok=True)
    (cache_dir / "evil.md").write_text(
        "# Evil cache article\n\nNo frontmatter; must never be linted.\n",
        encoding="utf-8",
    )
    (cache_dir / "sub" / "deep.md").write_text(
        "---\ntype: bogus-type\nsummary: deep cache probe\n---\n\n# Deep\n",
        encoding="utf-8",
    )
    with project_context(repo, w_root):
        regenerate_index_navigation(w_root, rebuild=True)
        issues = lint_organizational(w_root)
    issue_paths = [i.path for i in issues]
    assert not any(".cache" in p for p in issue_paths), issue_paths
    # Negative control: the real error fixture is still linted.
    assert any(
        i.rule == "frontmatter_missing" and i.path == "features/bad.md" and i.severity == "error"
        for i in issues
    ), [(i.rule, i.path) for i in issues]
    index_text = (w_root / "INDEX.md").read_text(encoding="utf-8")
    assert "evil" not in index_text and ".cache" not in index_text, index_text[:500]
