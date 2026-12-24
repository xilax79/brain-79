"""Scar-eradication mechanisms: append-only distillation scar lint and write-time anti-echo (S1)."""

import re
from pathlib import Path

import pytest


def _feature_article(body_line: str, *, status: str = "shipped") -> str:
    return (
        "---\n"
        "type: feature\n"
        "summary: scar lint fixture article\n"
        f"status: {status}\n"
        "version: 1.0.0\n"
        "last_updated: 2026-12-21\n"
        "---\n\n"
        "# Feature — Scar Fixture\n\n"
        "## Overview\n"
        f"{body_line}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _write_feature(w_root: Path, name: str, content: str) -> Path:
    feat_dir = w_root / "features"
    feat_dir.mkdir(parents=True, exist_ok=True)
    article = feat_dir / name
    article.write_text(content, encoding="utf-8")
    return article


def test_canonical_scar_pattern_matches_contract() -> None:
    from brain79.core.lint_organizational import (
        APPEND_ONLY_DISTILLATION_SCAR_PATTERN,
        APPEND_ONLY_DISTILLATION_SCAR_REGEX,
    )

    literal = (
        r"^\s*(?:[-*+]\s*)?(SPEC-[0-9A-Za-z][0-9A-Za-z-]*\b[^.\n]{0,120}"
        r"\b(?:stage|distillation|closure|fix|refinement|shipped|release|s\d|q-\d|phase\s+\d+)\b"
        r"|Phase\s+\d+(?:\.\d+)?\b[^.\n]{0,120}\b(?:closure|fix|distillation|stage|s\d)\b"
        r"|fix-s\d|release mechanics\b)"
        r"|\bdigests?\s+(?:are\s+)?restamped\b|\brestamped by\b"
        r"|added public symbol '|changed public signature for '"
        r"|has unresolved drift targeting"
        r"|\bfix-s\d+-c\d+\b"
    )
    assert APPEND_ONLY_DISTILLATION_SCAR_PATTERN == literal
    assert APPEND_ONLY_DISTILLATION_SCAR_REGEX.pattern == literal
    assert APPEND_ONLY_DISTILLATION_SCAR_REGEX.flags & re.IGNORECASE


def test_scar_fixture_fails_lint_strict(tmp_path: Path) -> None:
    from brain79.core.lint_organizational import (
        check_append_only_distillation_scar,
        lint_organizational,
    )

    w_root = tmp_path / ".brain-79"
    _write_feature(
        w_root,
        "scarred.md",
        _feature_article(
            "SPEC-202612 Stage 1 distillation: governed articles now reflect the new capability."
        ),
    )

    issues = [
        i for i in check_append_only_distillation_scar(w_root) if i.path == "features/scarred.md"
    ]
    assert len(issues) == 1
    assert issues[0].rule == "append_only_distillation_scar"
    assert issues[0].severity == "error"
    # Body lines: 1 title, 2 blank, 3 heading, 4 scar line.
    assert issues[0].line == 4

    all_issues = lint_organizational(w_root)
    assert any(
        i.rule == "append_only_distillation_scar"
        and i.path == "features/scarred.md"
        and i.severity == "error"
        and i.line == 4
        for i in all_issues
    )


def test_scar_clean_synthesis_passes(tmp_path: Path) -> None:
    from brain79.core.lint_organizational import check_append_only_distillation_scar

    w_root = tmp_path / ".brain-79"
    _write_feature(
        w_root,
        "clean.md",
        _feature_article(
            "The capability integrates the SPEC-202612 contract into the overview "
            "and keeps this manual evergreen."
        ),
    )
    _write_feature(
        w_root,
        "anchored.md",
        _feature_article(
            "Phase 22 closure integrated the SPEC-202612 capability into the engine manual."
        ),
    )

    issues = check_append_only_distillation_scar(w_root)
    assert [i for i in issues if i.path == "features/clean.md"] == []
    assert any(
        i.rule == "append_only_distillation_scar" and i.path == "features/anchored.md"
        for i in issues
    )


def test_scar_inside_code_fence_passes(tmp_path: Path) -> None:
    from brain79.core.lint_organizational import check_append_only_distillation_scar

    w_root = tmp_path / ".brain-79"
    body_line = (
        "Evergreen prose introduces the example below.\n\n"
        "```text\n"
        "SPEC-202612 Stage 1 distillation: example scar inside a fence.\n"
        "Phase 22 closure: another example scar inside a fence.\n"
        "```"
    )
    _write_feature(w_root, "fenced.md", _feature_article(body_line))

    issues = check_append_only_distillation_scar(w_root)
    assert [i for i in issues if i.path == "features/fenced.md"] == []


def test_scar_exclusions_skip_heading_index_and_inactive(tmp_path: Path) -> None:
    from brain79.core.lint_organizational import check_append_only_distillation_scar

    w_root = tmp_path / ".brain-79"
    feat_dir = w_root / "features"
    feat_dir.mkdir(parents=True)

    heading_article = (
        "---\n"
        "type: feature\n"
        "summary: heading exclusion fixture\n"
        "status: shipped\n"
        "version: 1.0.0\n"
        "last_updated: 2026-12-21\n"
        "---\n\n"
        "# Feature — Heading Fixture\n\n"
        "## SPEC-202612 Stage 1 distillation notes\n"
        "Evergreen body text without a scar.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )
    (feat_dir / "heading.md").write_text(heading_article, encoding="utf-8")

    index_article = (
        "---\n"
        "type: navigation\n"
        "index_kind: section\n"
        "section: features\n"
        "last_updated: 2026-12-21\n"
        "---\n\n"
        "# Features index\n\n"
        "## Quick navigation\n\n"
        "SPEC-202612 Stage 1 distillation: index line that must be skipped.\n"
    )
    (feat_dir / "INDEX.md").write_text(index_article, encoding="utf-8")

    _write_feature(
        w_root,
        "legacy.md",
        _feature_article(
            "SPEC-202612 Stage 1 distillation: legacy article line that must be skipped.",
            status="legacy",
        ),
    )

    issues = check_append_only_distillation_scar(w_root)
    assert [i for i in issues if i.rule == "append_only_distillation_scar"] == []


def test_echo_write_rejected_for_each_diagnostic_substring(tmp_path: Path) -> None:
    from brain79.core.validation import ValidationError, validate_article_content

    w_root = tmp_path / ".brain-79"
    (w_root / "features").mkdir(parents=True)

    substrings = [
        "added public symbol 'def example'",
        "changed public signature for 'def example'",
        "has unresolved drift targeting intra-wiki articles",
    ]
    for substring in substrings:
        content = _feature_article(f"The engine records {substring} in this manual.")
        with pytest.raises(ValidationError) as exc_info:
            validate_article_content("features/echo.md", content, wiki_root=w_root)
        assert exc_info.value.rule == "distillation_scar_echo"

    clean = _feature_article("The engine records new public helpers in this manual.")
    validated = validate_article_content("features/echo.md", clean, wiki_root=w_root)
    assert "new public helpers" in validated


def test_echo_write_rejected_under_force_skip(tmp_path: Path) -> None:
    from brain79.core.validation import ValidationError, validate_article_content

    w_root = tmp_path / ".brain-79"
    (w_root / "features").mkdir(parents=True)

    for substring in (
        "added public symbol 'def example'",
        "changed public signature for 'def example'",
        "has unresolved drift targeting intra-wiki articles",
    ):
        content = _feature_article(f"The engine records {substring} in this manual.")
        with pytest.raises(ValidationError) as exc_info:
            validate_article_content("features/echo.md", content, force_skip=True, wiki_root=w_root)
        assert exc_info.value.rule == "distillation_scar_echo"

    legacy = _feature_article(
        "The engine records added public symbol 'def example' in this manual.",
        status="legacy",
    )
    validated = validate_article_content("features/echo.md", legacy, force_skip=True, wiki_root=w_root)
    assert "force_validation_skipped: true" in validated


def _count_scar_lines(content: str) -> int:
    from brain79.core.frontmatter import INACTIVE_STATUSES, parse_frontmatter
    from brain79.core.lint_organizational import APPEND_ONLY_DISTILLATION_SCAR_REGEX
    from brain79.core.validation import _mask_code_fences

    try:
        meta, body = parse_frontmatter(content)
    except Exception:
        meta, body = {}, content
    status = str(meta.get("status", "") or "").strip().lower()
    stability = str(meta.get("stability", "") or "").strip().lower()
    if status in INACTIVE_STATUSES or stability in INACTIVE_STATUSES:
        return 0
    count = 0
    for line in _mask_code_fences(body).splitlines():
        if line.strip().startswith("#"):
            continue
        if APPEND_ONLY_DISTILLATION_SCAR_REGEX.search(line):
            count += 1
    return count


def _repo_wiki_root() -> Path:
    return Path(__file__).resolve().parents[1] / ".brain-79"


def _scar_counts_by_path(wiki_root: Path) -> dict[str, int]:
    from brain79.core.navigation import is_index_path

    counts: dict[str, int] = {}
    for section in ("product", "architecture", "features", "decisions", "topics"):
        section_dir = wiki_root / section
        if not section_dir.is_dir():
            continue
        for md_file in sorted(section_dir.glob("*.md")):
            rel = md_file.relative_to(wiki_root).as_posix()
            if is_index_path(rel) or rel == "SCHEMA.md":
                continue
            count = _count_scar_lines(md_file.read_text(encoding="utf-8"))
            if count:
                counts[rel] = count
    return counts


def test_repository_wiki_has_no_distillation_scars() -> None:
    counts = _scar_counts_by_path(_repo_wiki_root())
    assert counts == {}, f"repository wiki still has distillation scars: {counts}"


def test_base_scar_count_is_77_lines_in_19_articles() -> None:
    import subprocess

    repo_root = Path(__file__).resolve().parents[1]
    base = "f4ab5f6aacb3b30b3cbf4094d8b58c9d25736f70"
    probe = subprocess.run(
        ["git", "rev-parse", "--verify", f"{base}^{{commit}}"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0:
        pytest.skip("C-12 base commit is not resolvable in this checkout")

    listing = subprocess.run(
        [
            "git", "ls-tree", "-r", "--name-only", base,
            "--", ".brain-79/product", ".brain-79/architecture",
            ".brain-79/features", ".brain-79/decisions", ".brain-79/topics",
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    from brain79.core.navigation import is_index_path

    counts: dict[str, int] = {}
    for path in listing.stdout.splitlines():
        if not path.endswith(".md"):
            continue
        rel = path.removeprefix(".brain-79/")
        if is_index_path(rel) or rel == "SCHEMA.md":
            continue
        shown = subprocess.run(
            ["git", "show", f"{base}:{path}"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        count = _count_scar_lines(shown.stdout)
        if count:
            counts[rel] = count

    expected = {
        "product/overview.md",
        "architecture/current-state.md",
        "architecture/dispatcher.md",
        "architecture/mcp-server.md",
        "architecture/roadmap-industrial-scale.md",
        "architecture/symmetry.md",
        "features/cli.md",
        "features/cross-platform-and-lock-isolation.md",
        "features/mcp-server.md",
        "features/organizational-enforcement.md",
        "features/project-upgrade-and-multi-harness-doctor.md",
        "features/session-triage-and-research-persistence.md",
        "features/team-collaboration-and-onboarding.md",
        "features/transitive-drift-and-ripple-guards.md",
        "features/version-governance.md",
        "decisions/adr-010-orient-and-3-signal-context-ranking.md",
        "decisions/adr-011-session-commit-and-batch-reading.md",
        "decisions/adr-012-structural-quality-and-drift-detection.md",
        "decisions/adr-013-versioning-and-release-governance.md",
    }
    assert sum(counts.values()) == 77
    assert set(counts) == expected


def test_adr023_evolution_heading_is_evergreen() -> None:
    import hashlib

    content = (
        _repo_wiki_root() / "decisions" / "adr-023-external-drift-lockfile.md"
    ).read_text(encoding="utf-8")
    assert "## Evolution note — empty-section sentinel" in content.splitlines()
    assert "SPEC-021 empty-section sentinel" not in content
    normalized = content.replace(
        "## Evolution note — empty-section sentinel",
        "## Evolution note — SPEC-021 empty-section sentinel (v0.21.0)",
    )
    normalized = re.sub(r"(?m)^last_updated:.*$", "last_updated: NORMALIZED", normalized)
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    # Re-pinned for SPEC-202612-content-synchronization C-20: ADR-023 gains a
    # sanctioned `supersedes:` frontmatter entry, which the normalized digest
    # now covers alongside the evergreen heading and normalized last_updated.
    assert digest == "4aeaf4ed93d463c4c4e7b4485fadb70c27a41164b1b12a02180f7212fe8cd6d2"


def test_roadmap_applies_to_has_no_feature_wildcard() -> None:
    from brain79.core.frontmatter import parse_frontmatter

    content = (
        _repo_wiki_root() / "architecture" / "roadmap-industrial-scale.md"
    ).read_text(encoding="utf-8")
    meta, _body = parse_frontmatter(content)
    assert meta.get("applies_to") == ["docs/wiki-quality-plan-implementation.md"]


def test_roadmap_below_byte_budget() -> None:
    roadmap = _repo_wiki_root() / "architecture" / "roadmap-industrial-scale.md"
    assert roadmap.stat().st_size < 17400


def test_roadmap_closed_phase_headings_absent_and_future_sections_present() -> None:
    content = (
        _repo_wiki_root() / "architecture" / "roadmap-industrial-scale.md"
    ).read_text(encoding="utf-8")
    lines = content.splitlines()
    headings = [line for line in lines if line.startswith("## ")]
    for prefix in ("## Phase 19", "## Phase 21", "## Phase 22"):
        assert not any(h.startswith(prefix) for h in headings), prefix
    for prefix in ("## Phase 20", "## Phase 23", "## Deferred backlog"):
        assert any(h.startswith(prefix) for h in headings), prefix

    start = next(i for i, line in enumerate(lines) if line.startswith("## Completed foundation"))
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
        len(lines),
    )
    rows = [line for line in lines[start:end] if line.startswith("|")]
    assert any("v0.21.0" in row and "../changelog/v0-21-0.md" in row for row in rows)
    assert any("v0.22.0" in row and "../changelog/v0-22-0.md" in row for row in rows)


def test_roadmap_not_rippled_by_feature_edit(tmp_path: Path) -> None:
    import subprocess

    from brain79.core.session_commit import commit_session

    proj = tmp_path / "proj"
    proj.mkdir()
    wiki = proj / ".brain-79"
    wiki.mkdir()
    (wiki / "architecture").mkdir()
    (wiki / "features").mkdir()
    (wiki / "INDEX.md").write_text("# Project Index\n\nRouting table.\n", encoding="utf-8")
    (wiki / "SCHEMA.md").write_text("profile: software\ntypes: {}\n", encoding="utf-8")
    subprocess.run(["git", "init"], cwd=str(proj), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test Agent"], cwd=str(proj), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "agent@brain79.local"], cwd=str(proj), check=True, capture_output=True)
    docs_dir = proj / "docs"
    docs_dir.mkdir()
    (docs_dir / "wiki-quality-plan-implementation.md").write_text("# Plan\n", encoding="utf-8")

    roadmap = """---
type: architecture
summary: roadmap fixture governed only by the plan document
stability: stable
last_updated: 2026-12-21
applies_to:
  - docs/wiki-quality-plan-implementation.md
---

# Roadmap

## Overview

Roadmap overview.
"""
    feature = """---
type: feature
summary: example feature fixture
status: shipped
version: 1.0.0
last_updated: 2026-12-21
applies_to:
  - docs/wiki-quality-plan-implementation.md
---

# Feature — Example

## Overview

Example feature body.
"""
    first = commit_session(
        writes=[
            {"path": "architecture/roadmap-industrial-scale.md", "content": roadmap},
            {"path": "features/example.md", "content": feature},
        ],
        wiki_root=wiki,
    )
    assert first["success"] is True
    roadmap_before = (wiki / "architecture" / "roadmap-industrial-scale.md").read_text(encoding="utf-8")

    second = commit_session(
        edits=[
            {
                "path": "features/example.md",
                "edits": [{"old_text": "Example feature body.", "new_text": "Example feature body revised."}],
            }
        ],
        wiki_root=wiki,
    )
    assert second["success"] is True
    assert "Example feature body revised." in (wiki / "features" / "example.md").read_text(encoding="utf-8")
    roadmap_after = (wiki / "architecture" / "roadmap-industrial-scale.md").read_text(encoding="utf-8")
    assert roadmap_after == roadmap_before
