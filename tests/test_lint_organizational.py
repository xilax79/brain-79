import json
from pathlib import Path

import pytest

from brain79.cli.dispatch import run_cli
from brain79.config import set_project_root
from brain79.core.init_project import init_project
from brain79.core.lint import lint_wiki
from brain79.core.lint_organizational import (
    check_article_atomicity,
    check_decision_leakage,
    check_force_skipped_articles,
    check_frontmatter_consistency,
    check_index_size,
    check_legacy_articles,
    check_navigation_freshness,
    check_prohibited_content,
    check_type_location_mismatch,
)
from brain79.core.navigation import register_article
from conftest import strip_seeded_foundational_articles


@pytest.fixture
def setup_wiki_root(tmp_path: Path) -> Path:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    set_project_root(project_dir)
    init_project(project_dir)
    # Restore the empty-wiki precondition these lint tests were written against.
    strip_seeded_foundational_articles(project_dir / ".brain-79")
    return project_dir


def test_check_index_size(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    index_path = wiki_root / "INDEX.md"
    lines = ["# Index\n", "## Project\n"] + [f"- Line {i}\n" for i in range(160)]
    index_path.write_text("".join(lines), encoding="utf-8")

    issues = check_index_size(wiki_root)
    assert len(issues) == 1
    assert issues[0].rule == "index_size_limit"
    assert issues[0].severity == "error"


def test_check_frontmatter_consistency(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    no_fm = wiki_root / "features" / "no_fm.md"
    no_fm.write_text("# No Frontmatter\n\nBody text\n", encoding="utf-8")

    issues = check_frontmatter_consistency(wiki_root)
    assert any(i.rule == "frontmatter_missing" and i.path == "features/no_fm.md" for i in issues)


def test_check_type_location_mismatch(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    bad_type = wiki_root / "features" / "bad_type.md"
    bad_type.write_text(
        "---\ntype: product\nlast_updated: 2026-08-11\n---\n\n# Bad Location\n",
        encoding="utf-8",
    )

    issues = check_type_location_mismatch(wiki_root)
    assert any(i.rule == "type_location_mismatch" for i in issues)


def test_check_decision_leakage(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    feature_file = wiki_root / "features" / "leak.md"
    feature_file.write_text(
        "---\ntype: feature\nlast_updated: 2026-08-11\n---\n\n"
        "# Feature\n\n- Decision: use SQLite for offline storage.\n\n"
        "```yaml\n- Decision: example in code fence\n```\n",
        encoding="utf-8",
    )

    issues = check_decision_leakage(wiki_root)
    assert len(issues) == 1
    assert issues[0].rule == "decision_leakage"
    assert issues[0].line == 8


def test_check_article_atomicity(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    large_file = wiki_root / "features" / "large.md"
    headers = [f"## Section {i}\nContent {i}\n" for i in range(14)]
    large_file.write_text(
        "---\ntype: feature\nlast_updated: 2026-08-11\n---\n\n# Large\n\n" + "".join(headers),
        encoding="utf-8",
    )

    issues = check_article_atomicity(wiki_root)
    assert any(i.rule == "article_not_atomic" for i in issues)


def test_check_prohibited_content(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    index_path = wiki_root / "INDEX.md"
    index_path.write_text(
        "# Index\n\n## Invalid Section Header\nText\n\n## Project\n- Decision: use Yjs\n",
        encoding="utf-8",
    )

    issues = check_prohibited_content(wiki_root)
    assert any(i.rule == "index_prohibited_header" for i in issues)
    assert any(i.rule == "index_prohibited_content" for i in issues)


def test_check_navigation_freshness(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(wiki_root, "features/login.md", "Login", "User login", "features")

    issues = check_navigation_freshness(wiki_root)
    assert len(issues) == 1
    assert issues[0].rule == "navigation_desync"


def test_check_legacy_articles(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    legacy_file = wiki_root / "features" / "old.md"
    legacy_file.write_text(
        "---\ntype: feature\nstatus: legacy\nlast_updated: 2026-08-11\n---\n\n# Old Feature\n",
        encoding="utf-8",
    )

    issues = check_legacy_articles(wiki_root)
    assert len(issues) == 1
    assert issues[0].rule == "legacy_needs_review"
    assert issues[0].severity == "info"


def test_check_force_skipped_articles(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    skip_file = wiki_root / "features" / "skipped.md"
    skip_file.write_text(
        "---\ntype: feature\nvalidation: force_skip\nlast_updated: 2026-08-11\n---\n\n# Skipped\n",
        encoding="utf-8",
    )

    issues = check_force_skipped_articles(wiki_root)
    assert len(issues) == 1
    assert issues[0].rule == "force_skipped_article"
    assert issues[0].severity == "warning"


def test_lint_wiki_includes_organizational_health(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    no_fm = wiki_root / "features" / "no_fm.md"
    no_fm.write_text("# No Frontmatter\n", encoding="utf-8")

    report = lint_wiki()
    assert "## Organizational Health" in report
    assert "frontmatter_missing" in report or "lacks frontmatter" in report


def test_cli_lint_flags(setup_wiki_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code_suggest = run_cli("lint", ["--suggest-extract"])
    assert code_suggest == 0
    captured = capsys.readouterr()
    assert "Suggested Extractions from INDEX.md" in captured.out

    code_json = run_cli("lint", ["--format", "json"])
    assert code_json == 0
    captured_json = capsys.readouterr()
    data = json.loads(captured_json.out)
    assert "issues" in data
    assert "report" in data


def test_cli_lint_strict_exit_codes(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"

    # Fill in placeholders in INDEX.md so it is clean
    clean_index = """---
type: navigation
last_updated: 2026-08-11
---

# Project index

## Quick navigation
- [Schema](SCHEMA.md)
"""
    (wiki_root / "INDEX.md").write_text(clean_index, encoding="utf-8")

    # Clean customized template -> expect exit 0
    code_fresh = run_cli("lint", ["--strict"])
    assert code_fresh == 0

    # Wiki with missing frontmatter error -> expect exit 1
    bad = wiki_root / "features" / "no_fm.md"
    bad.write_text("# No frontmatter\n", encoding="utf-8")
    code_bad = run_cli("lint", ["--strict"])
    assert code_bad == 1


def test_atomicity_check_excludes_decisions(tmp_path: Path) -> None:
    """BUG-5: decisions/ articles with many H2 should NOT be flagged as non-atomic."""
    project = tmp_path / "project"
    project.mkdir()
    set_project_root(project)
    init_project(project)

    dec_dir = project / ".brain-79" / "decisions"
    dec_dir.mkdir(exist_ok=True)
    adr_content = """---
type: decision
status: legacy
last_updated: 2026-08-11
---

# Decision 1

## Status

## Context

## Decision

## Consequences

## Alternatives Considered

## References

## Related Decisions

## Examples

## Implementation Notes

## Open Questions
"""
    (dec_dir / "adr-001.md").write_text(adr_content, encoding="utf-8")

    issues = check_article_atomicity(project / ".brain-79")
    atomicity_issues = [i for i in issues if i.rule == "article_not_atomic"]
    assert len(atomicity_issues) == 0


def test_atomicity_check_still_flags_features(tmp_path: Path) -> None:
    """BUG-5: features/ articles with many H2 should still be flagged."""
    project = tmp_path / "project"
    project.mkdir()
    set_project_root(project)
    init_project(project)

    feat_dir = project / ".brain-79" / "features"
    feat_dir.mkdir(exist_ok=True)
    feat_content = """---
type: feature
status: planned
version: 0.1.0
last_updated: 2026-08-11
---

# Feature

""" + "\n\n".join(f"## Section {i}\n" for i in range(14))

    (feat_dir / "f.md").write_text(feat_content, encoding="utf-8")

    issues = check_article_atomicity(project / ".brain-79")
    atomicity_issues = [i for i in issues if i.rule == "article_not_atomic"]
    assert len(atomicity_issues) == 1
    assert "features/f.md" in atomicity_issues[0].path


def test_unfilled_placeholder_detected(tmp_path: Path) -> None:
    """BUG-11: unfilled HTML placeholders in INDEX.md are flagged if present."""
    from brain79.core.lint_organizational import check_unfilled_placeholders

    wiki_root = tmp_path / ".brain-79"
    wiki_root.mkdir()
    index_with_placeholders = """---
type: navigation
last_updated: 2026-08-11
---

# Project index

## Project
**Name:** <!-- project name -->
**Purpose:** <!-- one sentence -->
**Status:** <!-- e.g. Active -->

## Quick navigation
"""
    (wiki_root / "INDEX.md").write_text(index_with_placeholders, encoding="utf-8")

    issues = check_unfilled_placeholders(wiki_root)
    unfilled = [i for i in issues if i.rule == "index_unfilled_placeholder"]
    assert len(unfilled) >= 3, f"Expected ≥3 unfilled placeholders, got {len(unfilled)}"

    # Each issue should be severity=warning with the placeholder text
    for issue in unfilled:
        assert issue.severity == "warning"
        assert "<!--" in issue.message


def test_unfilled_placeholder_passes_after_customization(tmp_path: Path) -> None:
    """After user fills in real values, linter reports no unfilled placeholders."""
    from brain79.core.init_project import init_project
    from brain79.core.lint_organizational import check_unfilled_placeholders

    project = tmp_path / "project"
    project.mkdir()
    set_project_root(project)
    init_project(project)
    wiki_root = project / ".brain-79"

    # Replace INDEX.md with content that has no placeholders
    real_index = """---
type: navigation
last_updated: 2026-08-11
---

## Project

**Name:** Real Project
**Purpose:** A real project.
**Status:** Production

## Current focus
- Real work.

## Known issues
- None.

## Roadmap
- Real roadmap.
"""
    (wiki_root / "INDEX.md").write_text(real_index, encoding="utf-8")

    issues = check_unfilled_placeholders(wiki_root)
    unfilled = [i for i in issues if i.rule == "index_unfilled_placeholder"]
    assert len(unfilled) == 0


def test_unfilled_placeholder_in_code_fence_ignored(tmp_path: Path) -> None:
    """Placeholder inside a code fence is masked (not flagged)."""
    from brain79.core.init_project import init_project
    from brain79.core.lint_organizational import check_unfilled_placeholders

    project = tmp_path / "project"
    project.mkdir()
    set_project_root(project)
    init_project(project)
    wiki_root = project / ".brain-79"

    content_with_fence = """---
type: navigation
last_updated: 2026-08-11
---

## Project

**Name:** Real

```
<!-- project name -->
```

This is documentation showing the placeholder syntax.
"""
    (wiki_root / "INDEX.md").write_text(content_with_fence, encoding="utf-8")

    issues = check_unfilled_placeholders(wiki_root)
    unfilled = [i for i in issues if i.rule == "index_unfilled_placeholder"]
    assert len(unfilled) == 0


def test_check_index_desync_detects_missing_and_stale_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """BUG-009: check_index_desync detects missing on-disk articles and stale INDEX.md links and blocks lint --strict."""
    from brain79 import config
    from brain79.cli.dispatch import dispatch_cmd
    from brain79.core.init_project import init_project
    from brain79.core.lint_organizational import check_index_desync

    project = tmp_path / "project"
    project.mkdir()
    monkeypatch.setattr(config, "_project_root", project)
    init_project(project, auto_git_init=False, install_git_hooks_flag=False)
    wiki_root = project / ".brain-79"

    # Empty wiki has no index_desync issues
    assert check_index_desync(wiki_root) == []

    # Missing INDEX.md does not regress
    (wiki_root / "INDEX.md").unlink()
    assert check_index_desync(wiki_root) == []

    # Restore INDEX.md with only 1 of 2 on-disk articles + 1 stale link
    (wiki_root / "features").mkdir(parents=True, exist_ok=True)
    (wiki_root / "features" / "a.md").write_text(
        "---\ntype: feature\nsummary: feature a\nstatus: shipped\nlast_updated: 2026-11-21\n---\n\n# Feature A\n\n## Overview\nA.\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    (wiki_root / "features" / "b.md").write_text(
        "---\ntype: feature\nsummary: feature b\nstatus: shipped\nlast_updated: 2026-11-21\n---\n\n# Feature B\n\n## Overview\nB.\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    (wiki_root / "INDEX.md").write_text(
        "---\ntype: navigation\nlast_updated: 2026-11-21\n---\n\n# Project index\n\n## Quick navigation\n\n### Features\n- [Feature A](features/a.md) — feature a\n- [Ghost](features/ghost.md) — stale\n",
        encoding="utf-8",
    )

    issues = check_index_desync(wiki_root)
    assert len(issues) == 1
    assert issues[0].rule == "index_desync"
    assert issues[0].severity == "error"
    assert "features/b.md" in issues[0].message
    assert "features/ghost.md" in issues[0].message
    assert "brain79 navigate --regenerate --rebuild" in issues[0].actionable

    # lint --strict blocks on index_desync
    rc = dispatch_cmd("lint", ["--strict"])
    assert rc == 1

    # lint --strict still blocks on index_desync even under enforcement: balanced
    schema_path = wiki_root / "SCHEMA.md"
    schema_text = schema_path.read_text(encoding="utf-8").replace("enforcement: strict", "enforcement: balanced")
    schema_path.write_text(schema_text, encoding="utf-8")
    rc_balanced = dispatch_cmd("lint", ["--strict"])
    assert rc_balanced == 1

