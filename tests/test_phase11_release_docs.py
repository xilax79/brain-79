"""Tests for Phase 11 Stage 4: Honest README positioning and CHANGELOG release notes (AC-11.9)."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_readme_documents_limitations_profiles_and_native_harnesses() -> None:
    """AC-11.9: README.md contains Limitations and trade-offs, core/full profiles, and native harnesses."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert "## Limitations and trade-offs" in readme
    assert "Python 3.11+" in readme
    assert "AST Guard C" in readme
    assert "TF-IDF" in readme

    # Focused MCP surface & CLI superset
    assert "9 hot-path tools" in readme
    assert "23-command" in readme
    assert "brain79[polyglot]" in readme
    assert "brain79 stats" in readme
    assert "language-agnostic" in readme.lower()

    # Native harnesses
    for harness_path in (
        "AGENTS.md",
        "CLAUDE.md",
        ".cursor/rules/brain79.mdc",
        ".github/copilot-instructions.md",
        ".agents/plugins/brain79/",
    ):
        assert harness_path in readme, f"README.md must document {harness_path}"


def test_changelog_documents_pre_ga_policy_and_v0_12_0_migration_notes() -> None:
    """AC-11.9: the canonical wiki changelog documents ADR-017 pre-GA policy and v0.12.0 notes.

    Retargeted per SPEC-202612-content-synchronization C-8/C-26: root
    CHANGELOG.md is now a pointer, so the historical assertions run against
    the wiki changelog articles that carry the record.
    """
    changelog_dir = REPO_ROOT / ".brain-79" / "changelog"
    corpus = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted(changelog_dir.glob("*.md"))
        if p.name != "INDEX.md"
    )

    assert "ADR-017" in corpus
    assert "0.y.z" in corpus
    assert "--mcp-profile" in corpus
    assert "BRAIN79_MCP_PROFILE" in corpus
    assert "brain79 update-project" in corpus

    v0_12_0 = (changelog_dir / "v0-12-0.md").read_text(encoding="utf-8")
    assert "version: 0.12.0" in v0_12_0
    assert "English-first backlinks" in v0_12_0
