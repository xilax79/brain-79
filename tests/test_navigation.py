import concurrent.futures
from pathlib import Path
import re

import pytest

from brain79.cli.dispatch import run_cli
from brain79.config import set_project_root
from brain79.core.init_project import init_project
from brain79.core.navigation import (
    extract_title_and_summary,
    generate_quick_navigation,
    load_registry,
    regenerate_index_navigation,
    register_article,
    unregister_article,
)
from brain79.core.wiki import write_article
from conftest import strip_seeded_foundational_articles


@pytest.fixture
def setup_wiki_root(tmp_path: Path) -> Path:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    set_project_root(project_dir)
    init_project(project_dir)
    # Restore the empty-wiki precondition these registry tests were written against.
    strip_seeded_foundational_articles(project_dir / ".brain-79")
    return project_dir


def test_load_save_registry(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    reg = load_registry(wiki_root)
    assert reg == {"articles": []}

    register_article(
        wiki_root,
        "features/auth.md",
        "Authentication Feature",
        "Auth system details",
        "features",
    )
    reg2 = load_registry(wiki_root)
    assert len(reg2["articles"]) == 1
    assert reg2["articles"][0]["path"] == "features/auth.md"
    assert reg2["articles"][0]["title"] == "Authentication Feature"


def test_register_and_unregister_article(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(wiki_root, "features/f1.md", "F1", "F1 summary", "features")
    register_article(wiki_root, "features/f2.md", "F2", "F2 summary", "features")

    reg = load_registry(wiki_root)
    assert len(reg["articles"]) == 2

    # Update f1
    register_article(wiki_root, "features/f1.md", "F1 Updated", "New summary", "features")
    reg_updated = load_registry(wiki_root)
    assert len(reg_updated["articles"]) == 2
    f1_entry = next(a for a in reg_updated["articles"] if a["path"] == "features/f1.md")
    assert f1_entry["title"] == "F1 Updated"

    # Unregister f2
    unregister_article(wiki_root, "features/f2.md")
    reg_after_del = load_registry(wiki_root)
    assert len(reg_after_del["articles"]) == 1
    assert reg_after_del["articles"][0]["path"] == "features/f1.md"


def test_extract_title_and_summary() -> None:
    content = (
        "---\n"
        "type: feature\n"
        "status: planned\n"
        "version: 0.1.0\n"
        "last_updated: 2026-08-11\n"
        "---\n\n"
        "# My Great Feature\n\n"
        "This is the summary of the feature.\n\n"
        "## Details\n"
        "More text"
    )
    title, summary = extract_title_and_summary(content)
    assert title == "My Great Feature"
    assert summary == "This is the summary of the feature."


def test_extract_title_and_summary_from_frontmatter() -> None:
    content = (
        "---\n"
        "type: feature\n"
        "summary: Explicit one-line summary from frontmatter\n"
        "status: planned\n"
        "version: 0.1.0\n"
        "last_updated: 2026-10-29\n"
        "---\n\n"
        "# Frontmatter Summary Feature\n\n"
        "## Problem\n\n"
        "This body text should not be used as summary because frontmatter defined it."
    )
    title, summary = extract_title_and_summary(content)
    assert title == "Frontmatter Summary Feature"
    assert summary == "Explicit one-line summary from frontmatter"


def test_extract_title_and_summary_fallback_skips_colons_and_subheadings() -> None:
    content = (
        "---\n"
        "type: product\n"
        "last_updated: 2026-10-29\n"
        "---\n\n"
        "# Product Title\n\n"
        "## Problem\n\n"
        "LLMs maintain wikis that degrade organically:\n"
        "- They prefer writing to INDEX.md\n"
    )
    title, summary = extract_title_and_summary(content)
    assert title == "Product Title"
    # Should strip trailing colon and not use hanging colon
    assert not summary.endswith(":")


def test_write_article_with_frontmatter_summary_indexes_into_quick_nav(
    setup_wiki_root: Path,
) -> None:
    content = (
        "---\n"
        "type: feature\n"
        "summary: High-performance streaming audio pipeline.\n"
        "status: planned\n"
        "version: 1.0.0\n"
        "last_updated: 2026-10-29\n"
        "---\n\n"
        "# Audio Streaming\n\n"
        "## Overview\n"
        "Implementation details here.\n\n"
        "---\n\n"
        "[← Volver al Índice](../INDEX.md)\n"
    )
    write_article("features/audio.md", content)

    wiki_root = setup_wiki_root / ".brain-79"
    index_file = wiki_root / "INDEX.md"
    # Fill placeholders in template INDEX.md so strict lint passes
    filled_index = (
        index_file.read_text(encoding="utf-8")
        .replace("<!-- project name -->", "Test Project")
        .replace("<!-- one sentence: what problem does this project solve? -->", "Testing navigation.")
        .replace("<!-- e.g., Active development / Beta / Production / Maintenance -->", "Production")
    )
    index_file.write_text(filled_index, encoding="utf-8")

    index_content = (wiki_root / "INDEX.md").read_text(encoding="utf-8")
    assert "[Features](features/INDEX.md)" in index_content
    sec_content = (wiki_root / "features" / "INDEX.md").read_text(encoding="utf-8")
    assert "- [Audio Streaming](audio.md) — high-performance streaming audio pipeline." in sec_content

    # Strict lint check should pass with the back-link included and no placeholder warnings
    code = run_cli("lint", ["--strict"])
    assert code == 0


def test_generate_quick_navigation(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(wiki_root, "product/overview.md", "Overview", "Product overview", "product")
    register_article(wiki_root, "features/login.md", "Login Feature", "User login", "features")

    nav_md = generate_quick_navigation(wiki_root)
    assert "## Quick navigation" in nav_md
    assert "### Features" in nav_md
    assert "### Product" in nav_md
    assert "- [Login Feature](features/login.md) — User login" in nav_md
    assert "- [Overview](product/overview.md) — Product overview" in nav_md


def test_write_article_auto_registers(setup_wiki_root: Path) -> None:
    content = (
        "---\n"
        "type: feature\n"
        "status: planned\n"
        "version: 0.1.0\n"
        "last_updated: 2026-08-11\n"
        "---\n\n"
        "# Auto Registered\n\n"
        "Summary text.\n"
    )
    write_article("features/auto.md", content)

    wiki_root = setup_wiki_root / ".brain-79"
    reg = load_registry(wiki_root)
    assert any(a["path"] == "features/auto.md" for a in reg["articles"])


def test_regenerate_index_navigation(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    (wiki_root / "features").mkdir(parents=True, exist_ok=True)
    (wiki_root / "features" / "search.md").write_text("# Search Feature\nSearch wiki", encoding="utf-8")
    register_article(wiki_root, "features/search.md", "Search Feature", "Search wiki", "features")

    msg = regenerate_index_navigation(wiki_root)
    assert msg == "INDEX.md Quick navigation regenerated."

    index_content = (wiki_root / "INDEX.md").read_text(encoding="utf-8")
    assert "## Quick navigation" in index_content
    assert "[Features](features/INDEX.md)" in index_content
    sec_content = (wiki_root / "features" / "INDEX.md").read_text(encoding="utf-8")
    assert "- [Search Feature](search.md) — Search wiki" in sec_content


def test_cli_navigate(setup_wiki_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = run_cli("navigate", ["--regenerate"])
    assert code == 0
    captured = capsys.readouterr()
    assert "INDEX.md Quick navigation regenerated." in captured.out


def test_core_regenerate_navigation(setup_wiki_root: Path) -> None:
    res = regenerate_index_navigation(setup_wiki_root / ".brain-79")
    assert res == "INDEX.md Quick navigation regenerated."


def test_concurrent_registry_writes(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"

    def _worker(i: int) -> None:
        register_article(
            wiki_root,
            f"features/f{i}.md",
            f"Feature {i}",
            f"Summary {i}",
            "features",
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(_worker, i) for i in range(10)]
        concurrent.futures.wait(futures)

    reg = load_registry(wiki_root)
    assert len(reg["articles"]) == 10


def test_see_all_link_uses_anchor(setup_wiki_root: Path) -> None:
    """BUG-2: All articles should be listed (no truncation + broken anchor)."""
    wiki_root = setup_wiki_root / ".brain-79"
    for i in range(52):
        register_article(
            wiki_root,
            f"features/f{i:02d}.md",
            f"Feature {i:02d}",
            f"Summary {i:02d}",
            "features",
        )

    nav = generate_quick_navigation(wiki_root)
    assert nav.count("- [Feature") == 52
    assert "See all" not in nav
    assert "[→](#" not in nav


def test_regenerate_index_navigation_deduplicates(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    index_path = wiki_root / "INDEX.md"
    index_path.write_text(
        "# Index\n\n## Quick navigation\nOld section 1\n\n## Quick navigation\nOld section 2\n",
        encoding="utf-8",
    )
    register_article(wiki_root, "features/f1.md", "F1", "Sum", "features")

    regenerate_index_navigation(wiki_root)
    content = index_path.read_text(encoding="utf-8")
    assert content.count("## Quick navigation") == 1


def test_pure_index_navigation_lifecycle(setup_wiki_root: Path) -> None:
    """Ensure INDEX.md operates cleanly as a pure routing table without freeform prose blocks."""
    from brain79.core.wiki import write_article

    wiki_root = setup_wiki_root / ".brain-79"

    # Start with canonical template index
    index_path = wiki_root / "INDEX.md"
    index_content = index_path.read_text(encoding="utf-8")
    assert "## Current focus" not in index_content
    assert "## Roadmap" not in index_content

    # Write an article with frontmatter summary
    art_content = (
        "---\n"
        "type: feature\n"
        "summary: Pure routing table verification\n"
        "status: planned\n"
        "version: 1.0.0\n"
        "last_updated: 2026-10-30\n"
        "---\n\n"
        "# Pure Routing\n\n"
        "Body content.\n\n"
        "---\n\n"
        "[← Volver al Índice](../INDEX.md)\n"
    )
    write_article("features/pure.md", art_content)

    updated_index = index_path.read_text(encoding="utf-8")
    assert "[Features](features/INDEX.md)" in updated_index
    sec_index = (wiki_root / "features" / "INDEX.md").read_text(encoding="utf-8")
    assert "[Pure Routing](pure.md) — pure routing table verification" in sec_index
    # Verify no accidental text injection
    assert "## Current focus" not in updated_index
    assert "## Roadmap" not in updated_index
    # Verify last_updated is refreshed to ISO date and not left as YYYY-MM-DD
    assert "last_updated: YYYY-MM-DD" not in updated_index
    assert re.search(r"last_updated:\s*\d{4}-\d{2}-\d{2}", updated_index) is not None


def test_escape_markdown_in_titles(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(
        wiki_root,
        "features/x.md",
        "Title with [brackets] and **bold**",
        "summary",
        "features",
    )
    nav = generate_quick_navigation(wiki_root)
    assert "- [Title with \\[brackets\\] and \\*\\*bold\\*\\*](features/x.md) — summary" in nav

    register_article(
        wiki_root,
        "features/y.md",
        "Title with _underscore_",
        "summary 2",
        "features",
    )
    nav2 = generate_quick_navigation(wiki_root)
    assert "\\_underscore\\_" in nav2


def test_escape_markdown_full_chars(setup_wiki_root: Path) -> None:
    """BUG-3/12: GFM inline chars escaped (except backticks, which are valid inline code)."""
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(
        wiki_root,
        "features/x.md",
        "Title with _italic_, **bold**, `code`, ~~strike~~",
        "Summary with <tag> and > arrow",
        "features",
    )
    nav = generate_quick_navigation(wiki_root)

    assert "\\_italic\\_" in nav
    assert "\\*\\*bold\\*\\*" in nav
    assert "\\`code\\`" not in nav
    assert "`code`" in nav
    assert "\\~\\~strike\\~\\~" in nav
    assert "\\<tag\\>" in nav
    assert "\\> arrow" in nav


def test_root_section_header(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(wiki_root, "loose.md", "Loose Article", "Summary", "root")
    nav = generate_quick_navigation(wiki_root)
    assert "### General" in nav
    assert "### Root" not in nav


def test_register_path_traversal_validation(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    with pytest.raises(ValueError, match="Invalid path for navigation registry"):
        register_article(wiki_root, "../outside.md", "Outside", "Summary", "features")
    with pytest.raises(ValueError, match="Invalid path for navigation registry"):
        register_article(wiki_root, "/etc/passwd", "Passwd", "Summary", "features")


def test_register_rejects_empty_path(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    for bad in ["", "   ", "\t\n"]:
        with pytest.raises(ValueError, match="Invalid path"):
            register_article(wiki_root, bad, "X", "sum", "features")


def test_escape_markdown_in_summaries(setup_wiki_root: Path) -> None:
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(
        wiki_root,
        "features/x.md",
        "Title",
        "Summary with [brackets] and **bold**",
        "features",
    )
    nav = generate_quick_navigation(wiki_root)
    assert "\\[brackets\\]" in nav
    assert "\\*\\*bold\\*\\*" in nav


# =============================================================================
# Phase 10 Stage 1: AC-10.1 & AC-10.2
# =============================================================================


def test_register_article_normalizes_section_case(setup_wiki_root: Path) -> None:
    """AC-10.1: register_article normalizes section keys to lowercase."""
    wiki_root = setup_wiki_root / ".brain-79"
    register_article(wiki_root, "changelog/v0-1-0.md", "v0.1.0", "First release", "Changelog")
    register_article(wiki_root, "changelog/v0-2-0.md", "v0.2.0", "Second release", "changelog")

    reg = load_registry(wiki_root)
    sections = [a["section"] for a in reg["articles"]]
    assert sections == ["changelog", "changelog"]

    nav = generate_quick_navigation(wiki_root)
    assert nav.count("### Changelog") == 1


def test_generate_quick_navigation_normalizes_mixed_case_registry(setup_wiki_root: Path) -> None:
    """AC-10.1: generate_quick_navigation collapses mixed-case sections into one header."""
    import json

    wiki_root = setup_wiki_root / ".brain-79"
    reg_path = wiki_root / ".navigation_registry.json"
    reg_path.write_text(
        json.dumps(
            {
                "articles": [
                    {
                        "path": "changelog/v0-1-0.md",
                        "title": "v0.1.0",
                        "summary": "First release",
                        "section": "Changelog",
                    },
                    {
                        "path": "changelog/v0-2-0.md",
                        "title": "v0.2.0",
                        "summary": "Second release",
                        "section": "changelog",
                    },
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    nav = generate_quick_navigation(wiki_root)
    assert nav.count("### Changelog") == 1
    assert "- [v0.1.0](changelog/v0-1-0.md)" in nav
    assert "- [v0.2.0](changelog/v0-2-0.md)" in nav


def test_regenerate_index_navigation_self_heals_mixed_case_sections(setup_wiki_root: Path) -> None:
    """AC-10.1: regenerate_index_navigation self-heals mixed-case sections in registry and INDEX.md."""
    import json

    wiki_root = setup_wiki_root / ".brain-79"
    (wiki_root / "changelog").mkdir(parents=True, exist_ok=True)
    (wiki_root / "changelog" / "v0-1-0.md").write_text("# v0.1.0\nFirst release\n", encoding="utf-8")
    (wiki_root / "changelog" / "v0-2-0.md").write_text("# v0.2.0\nSecond release\n", encoding="utf-8")

    reg_path = wiki_root / ".navigation_registry.json"
    reg_path.write_text(
        json.dumps(
            {
                "articles": [
                    {
                        "path": "changelog/v0-1-0.md",
                        "title": "v0.1.0",
                        "summary": "First release",
                        "section": "Changelog",
                    },
                    {
                        "path": "changelog/v0-2-0.md",
                        "title": "v0.2.0",
                        "summary": "Second release",
                        "section": "changelog",
                    },
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    regenerate_index_navigation(wiki_root)

    healed_reg = load_registry(wiki_root)
    assert all(a["section"] == "changelog" for a in healed_reg["articles"])

    index_content = (wiki_root / "INDEX.md").read_text(encoding="utf-8")
    assert index_content.count("[Changelog](changelog/INDEX.md)") == 1
    assert (wiki_root / "changelog" / "INDEX.md").is_file()


def test_lock_hierarchy_enforces_global_order(setup_wiki_root: Path) -> None:
    """AC-10.2: Lock hierarchy enforces _transaction -> _registry -> _drift_lock -> _drift_manifest -> INDEX.md."""
    from brain79.core.locks import LOCK_HIERARCHY, acquire_wiki_lock

    assert LOCK_HIERARCHY == (
        "_transaction.lock",
        "_registry.lock",
        "_drift_lock.lock",
        "_drift_manifest.lock",
        "INDEX.md.lock",
    )

    wiki_root = setup_wiki_root / ".brain-79"

    # Valid order succeeds
    with acquire_wiki_lock(wiki_root, "_transaction.lock"):
        with acquire_wiki_lock(wiki_root, ".navigation_registry.json"):
            with acquire_wiki_lock(wiki_root, "drift.lock"):
                with acquire_wiki_lock(wiki_root, ".drift_manifest.json"):
                    with acquire_wiki_lock(wiki_root, "INDEX.md"):
                        pass

    # Reverse order raises RuntimeError
    with acquire_wiki_lock(wiki_root, "INDEX.md"):
        with pytest.raises(RuntimeError, match="Lock hierarchy violation"):
            with acquire_wiki_lock(wiki_root, ".navigation_registry.json"):
                pass

    with acquire_wiki_lock(wiki_root, ".drift_manifest.json"):
        with pytest.raises(RuntimeError, match="Lock hierarchy violation"):
            with acquire_wiki_lock(wiki_root, "drift.lock"):
                pass


def test_ordered_file_lock_double_release_and_force_release_safety(setup_wiki_root: Path) -> None:
    """R-1.2: Double-release on unacquired lock and force=True reentrant release maintain accurate tracking."""
    from brain79.core.locks import acquire_wiki_lock

    wiki_root = setup_wiki_root / ".brain-79"

    # 1. Double-release on an unacquired lock must not corrupt another held lock's tracking
    index_lock_1 = acquire_wiki_lock(wiki_root, "INDEX.md")
    index_lock_2 = acquire_wiki_lock(wiki_root, "INDEX.md")
    with index_lock_1:
        # Releasing an unacquired lock instance must be a no-op on _HELD_LOCKS
        index_lock_2.release()
        # index_lock_1 is still tracked, so acquiring lower-rank _registry.lock must still fail
        with pytest.raises(RuntimeError, match="Lock hierarchy violation"):
            with acquire_wiki_lock(wiki_root, ".navigation_registry.json"):
                pass

    # 2. Reentrant acquire + force=True release must clear all entries for that lock instance
    idx_lock = acquire_wiki_lock(wiki_root, "INDEX.md")
    idx_lock.acquire()
    idx_lock.acquire()
    idx_lock.release(force=True)
    # After force release, acquiring _registry.lock must succeed
    with acquire_wiki_lock(wiki_root, ".navigation_registry.json"):
        pass


def test_regenerate_index_navigation_no_unlocked_read_window(setup_wiki_root: Path) -> None:
    """AC-10.2: regenerate_index_navigation holds locks in order with zero unlocked read window."""
    from unittest.mock import patch

    import brain79.core.navigation as nav_mod

    wiki_root = setup_wiki_root / ".brain-79"
    (wiki_root / "features").mkdir(parents=True, exist_ok=True)
    (wiki_root / "features" / "f1.md").write_text("# Feature 1\nSummary 1\n", encoding="utf-8")
    register_article(wiki_root, "features/f1.md", "Feature 1", "Summary 1", "features")

    events: list[str] = []
    real_acquire = nav_mod.acquire_wiki_lock
    real_load = nav_mod.load_registry

    class _RecordingLock:
        def __init__(self, inner: object, name: str) -> None:
            self._inner = inner
            self._name = name

        def __enter__(self) -> object:
            events.append(f"acquire:{self._name}")
            return self._inner.__enter__()  # type: ignore[attr-defined]

        def __exit__(self, *args: object) -> object:
            events.append(f"release:{self._name}")
            return self._inner.__exit__(*args)  # type: ignore[attr-defined]

    def _wrapped_acquire(w_root: Path, rel_path: str, timeout: float = 10.0) -> object:
        return _RecordingLock(real_acquire(w_root, rel_path, timeout=timeout), rel_path)

    def _wrapped_load(w_root: Path) -> dict[str, object]:
        events.append("load_registry")
        return real_load(w_root)

    with (
        patch.object(nav_mod, "acquire_wiki_lock", side_effect=_wrapped_acquire),
        patch.object(nav_mod, "load_registry", side_effect=_wrapped_load),
    ):
        regenerate_index_navigation(wiki_root)

    # Every load_registry must happen while .navigation_registry.json lock is held
    reg_held = False
    for ev in events:
        if ev == "acquire:.navigation_registry.json":
            reg_held = True
        elif ev == "release:.navigation_registry.json":
            reg_held = False
        elif ev == "load_registry":
            assert reg_held, f"Unlocked load_registry detected in sequence: {events}"

    # INDEX.md lock must be acquired before releasing .navigation_registry.json lock
    assert events.index("acquire:INDEX.md") < events.index("release:.navigation_registry.json"), (
        f"Unlocked window between registry release and INDEX.md lock: {events}"
    )


def _stamp_old(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"^last_updated:.*$", "last_updated: 2020-01-01", text, flags=re.MULTILINE)
    path.write_text(text, encoding="utf-8", newline="\n")


def _register_materialized(wiki_root: Path, rel_dir: str, stem: str, title: str) -> None:
    target = wiki_root / rel_dir / f"{stem}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f"---\ntype: feature\ntitle: {title}\nsummary: {title} summary\nstatus: planned\nversion: 0.1.0\nlast_updated: 2026-01-01\n---\n\n# {title}\n",
        encoding="utf-8",
        newline="\n",
    )
    register_article(wiki_root, f"{rel_dir}/{stem}.md", title, f"{title} summary", rel_dir)


def _all_index_files(wiki_root: Path) -> list[Path]:
    return sorted(wiki_root.rglob("INDEX*.md"))


def test_regenerate_index_navigation_preserves_stamp_when_unchanged(setup_wiki_root: Path) -> None:
    """Timestamp-only regeneration must not rewrite INDEX files (clean worktree)."""
    wiki_root = setup_wiki_root / ".brain-79"
    _register_materialized(wiki_root, "features", "f1", "F1")
    regenerate_index_navigation(wiki_root)
    index_files = _all_index_files(wiki_root)
    assert (wiki_root / "INDEX.md").is_file()
    for path in index_files:
        _stamp_old(path)
    before = {path: path.read_text(encoding="utf-8") for path in index_files}
    regenerate_index_navigation(wiki_root)
    for path, content in before.items():
        assert path.read_text(encoding="utf-8") == content, path


def test_regenerate_rewrites_only_changed_indexes(setup_wiki_root: Path) -> None:
    """Substantive change rewrites only affected indexes; others keep their stamp."""
    wiki_root = setup_wiki_root / ".brain-79"
    _register_materialized(wiki_root, "features", "f1", "F1")
    _register_materialized(wiki_root, "topics", "t1", "T1")
    regenerate_index_navigation(wiki_root)
    index_files = _all_index_files(wiki_root)
    for path in index_files:
        _stamp_old(path)
    before = {path: path.read_text(encoding="utf-8") for path in index_files}
    _register_materialized(wiki_root, "features", "f2", "F2")
    regenerate_index_navigation(wiki_root)
    changed = [p for p in index_files if "F2" in p.read_text(encoding="utf-8")]
    assert changed, "expected at least one index to gain the new article"
    assert all("2020-01-01" not in p.read_text(encoding="utf-8") for p in changed)
    topics_index = wiki_root / "topics" / "INDEX.md"
    if topics_index.is_file():
        assert topics_index.read_text(encoding="utf-8") == before[topics_index]


def test_regenerate_flat_layout_preserves_stamp_when_unchanged(setup_wiki_root: Path) -> None:
    """Flat layout (schema_version 2): unchanged regen keeps stamp; change rewrites."""
    wiki_root = setup_wiki_root / ".brain-79"
    from brain79.core.frontmatter import clear_schema_cache

    schema_path = wiki_root / "SCHEMA.md"
    schema_path.write_text(
        "---\nprofile: software\nschema_version: 2\nenforcement: strict\nlast_updated: 2026-01-01\n---\n\n# Wiki schema\n",
        encoding="utf-8",
        newline="\n",
    )
    clear_schema_cache()
    _register_materialized(wiki_root, "features", "f1", "F1")
    regenerate_index_navigation(wiki_root)
    root_index = wiki_root / "INDEX.md"
    _stamp_old(root_index)
    before = root_index.read_text(encoding="utf-8")
    regenerate_index_navigation(wiki_root)
    assert root_index.read_text(encoding="utf-8") == before
    _register_materialized(wiki_root, "features", "f2", "F2")
    regenerate_index_navigation(wiki_root)
    after = root_index.read_text(encoding="utf-8")
    assert "F2" in after
    assert "2020-01-01" not in after


def test_atomic_write_if_changed_normalizes_crlf(tmp_path: Path) -> None:
    """A CRLF index with otherwise-identical content is rewritten as LF once."""
    from brain79.core.navigation import _atomic_write_lf_if_changed

    target = tmp_path / "INDEX.md"
    content = "---\nlast_updated: 2026-01-01\n---\nbody\n"
    target.write_bytes(content.replace("\n", "\r\n").encode("utf-8"))
    assert _atomic_write_lf_if_changed(target, content) is True
    assert b"\r\n" not in target.read_bytes()
    assert _atomic_write_lf_if_changed(target, content) is False
