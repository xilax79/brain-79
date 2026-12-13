"""Tests for SPEC-019 Stage 2: hierarchical bounded routing index, hex sharding,
rollback, 3-way merge driver, and orient/stats telemetry (AC-1 through AC-7).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from unittest.mock import patch

import filelock
import pytest

from brain79.core import navigation as nav_mod
from brain79.core import session_commit as sc_mod
from brain79.core import wiki as wiki_mod
from brain79.core.ci_check import run_ci_check
from brain79.core.context import rank_context_articles
from brain79.core.drift import check_article_drift, compute_applies_to_manifest
from brain79.core.frontmatter import (
    clear_schema_cache,
    normalize_backlink_footer,
    parse_frontmatter,
    validate_location_consistency,
)
from brain79.core.handoff_freshness import compute_wiki_digest
from brain79.core.init_project import ensure_gitattributes, init_project
from brain79.core.lint import collect_wiki_lint_results
from brain79.core.lint_organizational import (
    check_index_size,
    check_navigation_freshness,
    lint_organizational,
)
from brain79.core.navigation import (
    DEFAULT_SECTION_SHARD_THRESHOLD,
    is_index_path,
    merge_index_files,
    regenerate_index_navigation,
)
from brain79.core.orient import orient
from brain79.core.session_commit import commit_session
from brain79.core.stats import compute_stats
from brain79.core.validation import get_index_max_lines, validate_article_content
from brain79.core.wiki import list_articles, search_articles, write_many_articles


def _setup_v3_wiki(
    tmp_path: Path,
    *,
    profile: str = "software",
    index_max_lines: int | None = None,
    backlink_label: str | None = None,
) -> tuple[Path, Path]:
    """Create an initialized wiki configured with schema_version: 3 (hierarchical)."""
    project_root = tmp_path / "repo"
    project_root.mkdir(parents=True, exist_ok=True)
    init_project(
        project_root,
        install_git_hooks_flag=False,
        profile=profile,
        auto_git_init=False,
        install_merge_driver=False,
    )
    wiki_root = project_root / ".brain-79"
    lines = [
        "---",
        "type: schema",
        f"profile: {profile}",
        "schema_version: 3",
        "index_layout: hierarchical",
    ]
    if index_max_lines is not None:
        lines.append(f"index_max_lines: {index_max_lines}")
    if backlink_label is not None:
        lines.append(f'backlink_label: "{backlink_label}"')
    lines.extend(["last_updated: 2026-12-01", "---", "", "# Wiki schema", ""])
    (wiki_root / "SCHEMA.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    clear_schema_cache()
    return project_root, wiki_root


def _write_leaf(
    wiki_root: Path,
    rel_path: str,
    title: str,
    summary: str,
    *,
    doc_type: str = "feature",
    extra_fm: str = "",
) -> Path:
    """Write a valid leaf article directly to disk."""
    target = wiki_root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    is_root = "/" not in rel_path
    backlink = "[← Back to Index](INDEX.md)" if is_root else "[← Back to Index](../INDEX.md)"
    type_fields = ""
    if doc_type == "feature":
        type_fields = "status: planned\nversion: 0.1.0\n"
    elif doc_type == "architecture":
        type_fields = "stability: experimental\n"
    elif doc_type == "topic":
        type_fields = "status: active\n"
    content = (
        f"---\n"
        f"type: {doc_type}\n"
        f"summary: {summary}\n"
        f"{type_fields}"
        f"{extra_fm}"
        f"last_updated: 2026-12-01\n"
        f"---\n\n"
        f"# {title}\n\n"
        f"## Overview\n\n"
        f"Details for {title}.\n\n"
        f"{backlink}\n"
    )
    target.write_text(content, encoding="utf-8", newline="\n")
    return target


# ---------------------------------------------------------------------------
# AC-1: Canonical is_index_path() classifier and 16-subsystem exclusion
# ---------------------------------------------------------------------------


def test_is_index_path_and_16_subsystem_exclusion(tmp_path: Path) -> None:
    """AC-1: is_index_path() normalizes/validates paths and all subsystems exclude generated indexes."""
    # Positive matches
    assert is_index_path("INDEX.md") is True
    assert is_index_path("./INDEX.md") is True
    assert is_index_path(".brain-79/INDEX.md") is True
    assert is_index_path(r".brain-79\features\INDEX.md") is True
    assert is_index_path("features/INDEX.md") is True
    assert is_index_path("features/INDEX-0.md") is True
    assert is_index_path("features/INDEX-f.md") is True
    assert is_index_path(Path("architecture/INDEX-a.md")) is True

    # Negative matches
    assert is_index_path("../INDEX.md") is False
    assert is_index_path("features/../INDEX.md") is False
    assert is_index_path("_raw/INDEX.md") is False
    assert is_index_path("handoffs/INDEX.md") is False
    assert is_index_path(".locks/INDEX.md") is False
    assert is_index_path("features/INDEX-A.md") is False
    assert is_index_path("features/INDEX-g.md") is False
    assert is_index_path("features/INDEX-ab.md") is False
    assert is_index_path("features/sub/INDEX.md") is False
    assert is_index_path("features/auth.md") is False

    project_root, wiki_root = _setup_v3_wiki(tmp_path)
    (project_root / "src").mkdir()
    (project_root / "src" / "auth.py").write_text("def login():\n    return True\n", encoding="utf-8")

    _write_leaf(
        wiki_root,
        "features/auth.md",
        "Auth feature",
        "Authentication module",
        extra_fm='applies_to:\n  - "src/auth.py"\n',
    )
    _write_leaf(
        wiki_root,
        "product/umbrella.md",
        "Product umbrella",
        "Umbrella covering all features",
        doc_type="product",
        extra_fm='applies_to:\n  - ".brain-79/features/*.md"\n',
    )
    regenerate_index_navigation(wiki_root, rebuild=True)
    assert (wiki_root / "features" / "INDEX.md").is_file()

    # frontmatter.py: navigation type & backlink/autofill skipping
    validate_location_consistency({"type": "navigation"}, "features/INDEX.md")
    sec_index_text = (wiki_root / "features" / "INDEX.md").read_text(encoding="utf-8")
    assert normalize_backlink_footer(sec_index_text, "features/INDEX.md") == sec_index_text

    # drift.py: applies_to glob .brain-79/features/*.md must ignore features/INDEX.md
    _, _, tracked_targets = compute_applies_to_manifest(
        [".brain-79/features/*.md"], project_root, wiki_root, exclude_self_path="product/umbrella.md"
    )
    assert ".brain-79/features/INDEX.md" not in tracked_targets
    assert ".brain-79/features/auth.md" in tracked_targets

    # lint_organizational.py & lint.py: zero false positives on section indexes
    org_issues = lint_organizational(wiki_root)
    assert not any(
        i.path.endswith("features/INDEX.md") and i.rule != "index_size_limit"
        for i in org_issues
    )
    lint_res = collect_wiki_lint_results(wiki_root)
    assert [i for i in lint_res.org_issues if i.severity == "error"] == []
    assert lint_res.orphans == []

    # context.py: TF-IDF ranking excludes section indexes
    ranked = rank_context_articles(task="Index navigation quick", wiki_root=wiki_root)
    ranked_paths = [r[1].relative_to(wiki_root).as_posix() for r in ranked]
    assert "features/INDEX.md" not in ranked_paths
    assert "INDEX.md" not in ranked_paths

    # wiki.py: list_articles and search_articles exclude section indexes
    listed = list_articles(wiki_root=wiki_root)
    assert "features/INDEX.md" not in listed
    assert "features/auth.md" in listed
    from brain79.config import project_context

    with project_context(project_root, wiki_root):
        searched = search_articles("Quick navigation")
    assert all(r["path"] != "features/INDEX.md" for r in searched)

    # handoff_freshness.py: compute_wiki_digest excludes section indexes
    digest_before = compute_wiki_digest(wiki_root)
    (wiki_root / "features" / "INDEX.md").write_text(
        sec_index_text + "\n", encoding="utf-8", newline="\n"
    )
    digest_after = compute_wiki_digest(wiki_root)
    assert digest_before == digest_after

    # stats.py: total_articles counts only real articles (auth.md + umbrella.md)
    # plus the two SPEC-202612 init-seeded articles (product/overview.md,
    # architecture/overview.md), which are real articles under this contract.
    stats = compute_stats(wiki_root=wiki_root).to_dict()
    assert stats["wiki"]["total_articles"] == 4

    # curate.py: analyze_wiki_state().article_count excludes section/shard indexes
    from brain79.core.curate import analyze_wiki_state

    curate_state = analyze_wiki_state(wiki_root)
    # auth.md, umbrella.md, SCHEMA.md + 2 seeded articles (excludes INDEX.md & features/INDEX.md)
    assert curate_state.article_count == 5

    # handoff_freshness.py: changed_wiki_articles excludes section/shard indexes
    from brain79.core.handoff import write_handoff
    from brain79.core.handoff_freshness import compute_handoff_freshness

    write_handoff(
        session_summary="handoff baseline",
        pending_work=["next"],
        session_type="feature",
        boot_instruction="resume",
        wiki_root=wiki_root,
    )
    _write_leaf(wiki_root, "features/new_feat.md", "New Feat", "New feature summary")
    # Advance mtime past the 1-second ISO-8601 created_at resolution on non-git filesystems.
    future_ts = time.time() + 5.0
    os.utime(wiki_root / "features" / "new_feat.md", (future_ts, future_ts))
    regenerate_index_navigation(wiki_root, rebuild=True)
    h_files = sorted((wiki_root / "handoffs").rglob("*.md"))
    freshness = compute_handoff_freshness(h_files[-1], wiki_root=wiki_root)
    assert "features/INDEX.md" not in freshness.changed_wiki_articles
    assert "features/new_feat.md" in freshness.changed_wiki_articles

    # ci_check.py: clean on hierarchical wiki (only umbrella drift if any, no index_desync/index_size)
    ci_report = run_ci_check(project_root, enforcement="strict")
    assert ci_report.exit_code in (0, 1)
    assert not any(f.get("path", "").endswith("INDEX.md") for f in ci_report.issues)


# ---------------------------------------------------------------------------
# AC-2: Hierarchical root, section indexes, deterministic hex sharding, pruning
# ---------------------------------------------------------------------------


def test_hierarchical_generation_sharding_pruning_and_lint(tmp_path: Path) -> None:
    """AC-2: Root INDEX.md, unsharded section, hex-sharded section, pruning, and strict lint."""
    _, wiki_root = _setup_v3_wiki(tmp_path, profile="general", backlink_label="← Hub")

    # 150 topics (> DEFAULT_SECTION_SHARD_THRESHOLD=120), 10 context, 1 root article
    for i in range(150):
        _write_leaf(wiki_root, f"topics/topic_{i:03d}.md", f"Topic {i:03d}", f"Summary {i:03d}", doc_type="topic")
    for i in range(10):
        _write_leaf(
            wiki_root,
            f"context/ctx_{i:02d}.md",
            f"Context {i:02d}",
            f"Context summary {i:02d}",
            doc_type="context",
        )
    _write_leaf(wiki_root, "overview.md", "Root Overview", "Top level overview", doc_type="topic")

    regenerate_index_navigation(wiki_root, rebuild=True)

    root_text = (wiki_root / "INDEX.md").read_text(encoding="utf-8")
    root_meta, _ = parse_frontmatter(root_text)
    assert root_meta["type"] == "navigation"
    assert root_meta["index_kind"] == "root"
    assert "- [Context](context/INDEX.md) (10 articles)" in root_text
    assert "- [Topics](topics/INDEX.md) (150 articles)" in root_text
    assert "### General" in root_text
    assert "- [Root Overview](overview.md) — Top level overview" in root_text
    assert "topic_000.md" not in root_text
    assert len(root_text.splitlines()) <= 30

    # Unsharded context/INDEX.md
    ctx_text = (wiki_root / "context" / "INDEX.md").read_text(encoding="utf-8")
    ctx_meta, _ = parse_frontmatter(ctx_text)
    assert ctx_meta["index_kind"] == "section"
    assert ctx_meta["section"] == "context"
    assert "# Context index" in ctx_text
    assert "- [Context 00](ctx_00.md) — Context summary 00" in ctx_text
    assert "[← Hub](../INDEX.md)" in ctx_text

    # Sharded topics/INDEX.md + topics/INDEX-<hex>.md
    topics_hub_text = (wiki_root / "topics" / "INDEX.md").read_text(encoding="utf-8")
    topics_hub_meta, _ = parse_frontmatter(topics_hub_text)
    assert topics_hub_meta["index_kind"] == "section_hub"
    assert topics_hub_meta["section"] == "topics"
    assert "[← Hub](../INDEX.md)" in topics_hub_text

    shard_files = sorted((wiki_root / "topics").glob("INDEX-*.md"))
    assert len(shard_files) > 0
    for sf in shard_files:
        s_text = sf.read_text(encoding="utf-8")
        s_meta, _ = parse_frontmatter(s_text)
        expected_hex = sf.stem.split("-")[1]
        assert s_meta["index_kind"] == "shard"
        assert s_meta["section"] == "topics"
        assert s_meta["shard"] == expected_hex
        assert f"# Topics index (shard {expected_hex})" in s_text
        assert "[← Hub](../INDEX.md)" in s_text
        assert len(s_text.splitlines()) <= 150

    # Remove root overview.md (general profile maps topics/ & context/) before strict lint
    (wiki_root / "overview.md").unlink()
    regenerate_index_navigation(wiki_root, rebuild=True)

    # Strict lint passes with 0 errors, 0 warnings, 0 orphans
    lint_res = collect_wiki_lint_results(wiki_root)
    assert lint_res.broken_links == []
    assert lint_res.structural_errors == []
    assert [i for i in lint_res.org_issues if i.severity in ("error", "warning")] == []
    assert lint_res.orphans == []

    # Adding 151st topic modifies only its deterministic shard (+ hub count)
    new_rel = "topics/topic_150.md"
    target_hex = hashlib.sha256(new_rel.encode("utf-8")).hexdigest()[:1]
    before_shards = {
        sf.name: sf.read_text(encoding="utf-8")
        for sf in (wiki_root / "topics").glob("INDEX-*.md")
    }
    _write_leaf(wiki_root, new_rel, "Topic 150", "Summary 150", doc_type="topic")
    regenerate_index_navigation(wiki_root, rebuild=True)
    changed_shards = [
        name
        for name, old_txt in before_shards.items()
        if (wiki_root / "topics" / name).read_text(encoding="utf-8") != old_txt
    ]
    assert changed_shards == [f"INDEX-{target_hex}.md"]

    # Deleting all context articles prunes context/INDEX.md
    for p in (wiki_root / "context").glob("*.md"):
        if p.name != "INDEX.md":
            p.unlink()
    regenerate_index_navigation(wiki_root, rebuild=True)
    assert not (wiki_root / "context" / "INDEX.md").exists()


# ---------------------------------------------------------------------------
# AC-3: Root-only BFS orphan detection and hierarchy-wide index_desync
# ---------------------------------------------------------------------------


def test_root_only_bfs_orphan_and_hierarchy_desync(tmp_path: Path) -> None:
    """AC-3: Rogue unlinked section INDEX.md is orphan; missing leaf triggers index_desync."""
    _, wiki_root = _setup_v3_wiki(tmp_path)
    _write_leaf(wiki_root, "features/auth.md", "Auth", "Auth summary")
    regenerate_index_navigation(wiki_root, rebuild=True)

    # Case (a): rogue unlinked topics/INDEX.md + topics/rogue.md
    _write_leaf(wiki_root, "topics/rogue.md", "Rogue", "Rogue summary", doc_type="topic")
    (wiki_root / "topics" / "INDEX.md").write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: topics\nlast_updated: 2026-12-01\n---\n\n"
        "# Topics index\n\n## Quick navigation\n\n- [Rogue](rogue.md) — Rogue summary\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
        newline="\n",
    )
    lint_a = collect_wiki_lint_results(wiki_root)
    assert "topics/INDEX.md" in lint_a.orphans
    assert "topics/rogue.md" in lint_a.orphans

    # Remove rogue topics/ before Case (b)
    (wiki_root / "topics" / "INDEX.md").unlink()
    (wiki_root / "topics" / "rogue.md").unlink()

    # Case (b): missing leaf on disk vs features/INDEX.md triggers index_desync
    _write_leaf(wiki_root, "features/missing.md", "Missing", "Missing summary")
    lint_b = collect_wiki_lint_results(wiki_root)
    assert any(i.rule == "index_desync" for i in lint_b.org_issues)


# ---------------------------------------------------------------------------
# AC-4: schema_version: 2 flat dual-read and shard threshold clamping
# ---------------------------------------------------------------------------


def test_flat_v2_dual_read_and_shard_threshold_clamp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-4: v2 stays flat with zero section indexes; index_max_lines: 60 clamps shard threshold to 40."""
    # Case (a): schema_version: 2 flat wiki
    v2_root = tmp_path / "v2_repo"
    v2_root.mkdir()
    init_project(
        v2_root,
        install_git_hooks_flag=False,
        auto_git_init=False,
        install_merge_driver=False,
    )
    v2_wiki = v2_root / ".brain-79"
    (v2_wiki / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 2\nenforcement: strict\nlast_updated: 2026-12-01\n---\n\n# Wiki schema\n",
        encoding="utf-8",
        newline="\n",
    )
    clear_schema_cache()
    _write_leaf(v2_wiki, "features/a.md", "Alpha", "Alpha feature")
    regenerate_index_navigation(v2_wiki, rebuild=True)

    assert not (v2_wiki / "features" / "INDEX.md").exists()
    root_v2 = (v2_wiki / "INDEX.md").read_text(encoding="utf-8")
    assert "### Features" in root_v2
    assert "- [Alpha](features/a.md) — Alpha feature" in root_v2
    assert [i for i in collect_wiki_lint_results(v2_wiki).org_issues if i.severity == "error"] == []

    # Case (b): schema_version: 3 with index_max_lines: 60 -> effective_shard_threshold = 40
    _, v3_wiki = _setup_v3_wiki(tmp_path / "v3_clamp", index_max_lines=60)
    monkeypatch.delenv("BRAIN79_INDEX_MAX_LINES", raising=False)
    assert get_index_max_lines(v3_wiki) == 60
    for i in range(41):
        _write_leaf(v3_wiki, f"features/f_{i:02d}.md", f"Feat {i:02d}", f"Sum {i:02d}")
    regenerate_index_navigation(v3_wiki, rebuild=True)

    hub_meta, _ = parse_frontmatter((v3_wiki / "features" / "INDEX.md").read_text(encoding="utf-8"))
    assert hub_meta["index_kind"] == "section_hub"
    assert len(list((v3_wiki / "features").glob("INDEX-*.md"))) > 0
    assert check_index_size(v3_wiki) == []

    # Env override BRAIN79_INDEX_MAX_LINES=250
    monkeypatch.setenv("BRAIN79_INDEX_MAX_LINES", "250")
    assert get_index_max_lines(v3_wiki) == 250
    assert DEFAULT_SECTION_SHARD_THRESHOLD == 120


# ---------------------------------------------------------------------------
# AC-5: Atomic rollback of hierarchical indexes in session_commit & write_many
# ---------------------------------------------------------------------------


def test_hierarchical_index_rollback_session_commit_and_write_many(tmp_path: Path) -> None:
    """AC-5: OSError/filelock.Timeout in Pass 3 restores root INDEX.md and unlinks new section indexes."""
    _, wiki_root = _setup_v3_wiki(tmp_path)
    _write_leaf(wiki_root, "features/base.md", "Base", "Base feature")
    regenerate_index_navigation(wiki_root, rebuild=True)

    orig_root_index = (wiki_root / "INDEX.md").read_text(encoding="utf-8")
    orig_reg_bytes = (wiki_root / ".navigation_registry.json").read_bytes()
    assert not (wiki_root / "topics" / "INDEX.md").exists()

    def _failing_regen(w_root: Path, *, rebuild: bool = False) -> str:
        # Mutate root INDEX.md and create a new topics/INDEX.md midway before failing
        (w_root / "INDEX.md").write_text("CORRUPTED\n", encoding="utf-8", newline="\n")
        (w_root / "topics").mkdir(parents=True, exist_ok=True)
        (w_root / "topics" / "INDEX.md").write_text("NEW ROGUE\n", encoding="utf-8", newline="\n")
        raise OSError("injected disk full during index regen")

    # 1. session_commit rollback
    with patch.object(sc_mod, "regenerate_index_navigation", side_effect=_failing_regen):
        with pytest.raises(OSError, match="injected disk full"):
            commit_session(
                writes=[
                    {
                        "path": "topics/t1.md",
                        "content": (
                            "---\ntype: topic\nsummary: t1 summary\nstatus: active\nlast_updated: 2026-12-01\n---\n\n"
                            "# T1\n\n## Overview\n\nBody.\n"
                        ),
                    }
                ],
                allow_partial_ripple=True,
                wiki_root=wiki_root,
            )

    assert (wiki_root / "INDEX.md").read_text(encoding="utf-8") == orig_root_index
    assert (wiki_root / ".navigation_registry.json").read_bytes() == orig_reg_bytes
    assert not (wiki_root / "topics" / "INDEX.md").exists()
    assert not (wiki_root / "topics" / "t1.md").exists()

    # 2. write_many_articles rollback on filelock.Timeout (via navigation module seam)
    def _timeout_regen(w_root: Path, *, rebuild: bool = False) -> str:
        (w_root / "INDEX.md").write_text("CORRUPTED2\n", encoding="utf-8", newline="\n")
        (w_root / "topics").mkdir(parents=True, exist_ok=True)
        (w_root / "topics" / "INDEX.md").write_text("NEW ROGUE2\n", encoding="utf-8", newline="\n")
        raise filelock.Timeout(str(w_root / ".locks" / "INDEX.md.lock"))

    with patch.object(nav_mod, "regenerate_index_navigation", side_effect=_timeout_regen):
        with pytest.raises(filelock.Timeout):
            write_many_articles(
                [
                    {
                        "path": "topics/t2.md",
                        "content": (
                            "---\ntype: topic\nsummary: t2 summary\nstatus: active\nlast_updated: 2026-12-01\n---\n\n"
                            "# T2\n\n## Overview\n\nBody.\n"
                        ),
                    }
                ],
                wiki_root=wiki_root,
            )

    assert (wiki_root / "INDEX.md").read_text(encoding="utf-8") == orig_root_index
    assert (wiki_root / ".navigation_registry.json").read_bytes() == orig_reg_bytes
    assert not (wiki_root / "topics" / "INDEX.md").exists()
    assert not (wiki_root / "topics" / "t2.md").exists()


# ---------------------------------------------------------------------------
# AC-6: 3-way merge driver and depth-bounded .gitattributes
# ---------------------------------------------------------------------------


def test_merge_driver_all_variants_empty_base_delta_and_mismatch(tmp_path: Path) -> None:
    """AC-6: merge_index_files handles flat, root count delta, section, empty-%O shard, and mismatch."""
    # (b) Hierarchical root INDEX.md additive count delta: 40 -> 41 on both branches = 42
    base = tmp_path / "base_root.md"
    ours = tmp_path / "ours_root.md"
    theirs = tmp_path / "theirs_root.md"
    base.write_text(
        "---\ntype: navigation\nindex_kind: root\nlast_updated: 2026-12-01\n---\n\n"
        "# Project index\n\n## Quick navigation\n\n"
        "- [Features](features/INDEX.md) (40 articles) — feature specs\n",
        encoding="utf-8",
    )
    ours.write_text(
        "---\ntype: navigation\nindex_kind: root\nlast_updated: 2026-12-01\n---\n\n"
        "# Project index\n\n## Quick navigation\n\n"
        "- [Features](features/INDEX.md) (41 articles) — feature specs\n",
        encoding="utf-8",
    )
    theirs.write_text(
        "---\ntype: navigation\nindex_kind: root\nlast_updated: 2026-12-02\n---\n\n"
        "# Project index\n\n## Quick navigation\n\n"
        "- [Features](features/INDEX.md) (41 articles) — feature specs\n",
        encoding="utf-8",
    )
    rc_root = merge_index_files(base, ours, theirs)
    assert rc_root == 0
    merged_root = ours.read_text(encoding="utf-8")
    assert "(42 articles)" in merged_root

    # (c) Section INDEX.md with section-relative links and disk re-extraction
    _, wiki_root = _setup_v3_wiki(tmp_path / "sec_repo")
    _write_leaf(wiki_root, "features/shared.md", "Shared New", "Disk summary")
    s_base = tmp_path / "s_base.md"
    s_ours = tmp_path / "s_ours.md"
    s_theirs = tmp_path / "s_theirs.md"
    s_base.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n"
        "- [Shared Old](shared.md) — Old summary\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    s_ours.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n"
        "- [Alpha](alpha.md) — Alpha sum\n"
        "- [Shared Ours](shared.md) — Ours sum\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    s_theirs.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-02\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n"
        "- [Beta](beta.md) — Beta sum\n"
        "- [Shared Theirs](shared.md) — Theirs sum\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    rc_sec = merge_index_files(s_base, s_ours, s_theirs, wiki_root=wiki_root)
    assert rc_sec == 0
    merged_sec = s_ours.read_text(encoding="utf-8")
    assert "- [Alpha](alpha.md) — Alpha sum" in merged_sec
    assert "- [Beta](beta.md) — Beta sum" in merged_sec
    assert "- [Shared New](shared.md) — Disk summary" in merged_sec
    assert "[← Back to Index](../INDEX.md)" in merged_sec

    # (d) Empty %O concurrent shard add/add
    sh_base = tmp_path / "sh_base.md"
    sh_ours = tmp_path / "sh_ours.md"
    sh_theirs = tmp_path / "sh_theirs.md"
    sh_base.write_text("", encoding="utf-8")
    sh_ours.write_text(
        '---\ntype: navigation\nindex_kind: shard\nsection: features\nshard: "a"\nlast_updated: 2026-12-01\n---\n\n'
        "# Features index (shard a)\n\n## Quick navigation\n\n"
        "- [Feat A](feat_a.md) — Sum A\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    sh_theirs.write_text(
        '---\ntype: navigation\nindex_kind: shard\nsection: features\nshard: "a"\nlast_updated: 2026-12-02\n---\n\n'
        "# Features index (shard a)\n\n## Quick navigation\n\n"
        "- [Feat B](feat_b.md) — Sum B\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    rc_sh = merge_index_files(sh_base, sh_ours, sh_theirs)
    assert rc_sh == 0
    merged_sh = sh_ours.read_text(encoding="utf-8")
    assert "- [Feat A](feat_a.md) — Sum A" in merged_sh
    assert "- [Feat B](feat_b.md) — Sum B" in merged_sh

    # (e) section vs section_hub mismatch fails closed (exit 1 with conflict markers)
    m_base = tmp_path / "m_base.md"
    m_ours = tmp_path / "m_ours.md"
    m_theirs = tmp_path / "m_theirs.md"
    m_base.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n- [A](a.md) — A\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    m_ours.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n- [A](a.md) — A\n- [B](b.md) — B\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    m_theirs.write_text(
        "---\ntype: navigation\nindex_kind: section_hub\nsection: features\nlast_updated: 2026-12-02\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n- [Shard 0](INDEX-0.md) (10 articles)\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    rc_mis = merge_index_files(m_base, m_ours, m_theirs)
    assert rc_mis == 1
    assert "<<<<<<< ours" in m_ours.read_text(encoding="utf-8")


def test_gitattributes_depth_bounded_rules(tmp_path: Path) -> None:
    """AC-6: .brain-79/.gitattributes emits exact 6 depth-bounded lines."""
    wiki_root = tmp_path / ".brain-79"
    wiki_root.mkdir()
    ensure_gitattributes(wiki_root)
    content = (wiki_root / ".gitattributes").read_text(encoding="utf-8")
    expected_lines = [
        "INDEX.md merge=brain79-index",
        "*/INDEX.md merge=brain79-index",
        "*/INDEX-[0-9a-f].md merge=brain79-index",
        "drift.lock merge=brain79-drift-lock",
        "_raw/** !merge",
        "handoffs/** !merge",
    ]
    for line in expected_lines:
        assert line in content.splitlines()


# ---------------------------------------------------------------------------
# AC-7: Bounded orient() inlining and stats hierarchical telemetry
# ---------------------------------------------------------------------------


def test_orient_root_only_inlining_and_stats_telemetry(tmp_path: Path) -> None:
    """AC-7: orient() inlines root INDEX.md only (index_share < 0.25); stats reports hierarchical telemetry."""
    _, wiki_root = _setup_v3_wiki(tmp_path)
    sections = ["architecture", "changelog", "decisions", "features", "product", "topics"]
    type_map = {
        "architecture": "architecture",
        "changelog": "changelog",
        "decisions": "decision",
        "features": "feature",
        "product": "product",
        "topics": "topic",
    }
    for sec in sections:
        for i in range(26):
            _write_leaf(
                wiki_root,
                f"{sec}/{sec}_{i:02d}.md",
                f"{sec.capitalize()} {i:02d}",
                f"Summary for {sec} {i:02d}",
                doc_type=type_map[sec],
            )
    regenerate_index_navigation(wiki_root, rebuild=True)

    orient_out = orient(task="architecture features", wiki_root=wiki_root)
    assert "features/INDEX.md" in orient_out
    assert "# Features index" not in orient_out
    root_chars = len((wiki_root / "INDEX.md").read_text(encoding="utf-8"))
    assert root_chars / max(1, len(orient_out)) < 0.25

    stats = compute_stats(wiki_root=wiki_root).to_dict()
    w = stats["wiki"]
    cb = stats["context_budget"]
    assert w["index_layout"] == "hierarchical"
    assert w["section_index_count"] >= 6
    assert w["max_index_file_lines"] <= 150
    assert cb["full_wiki_chars"] == w["total_chars"] + w["index_chars"]


def test_cycle2_edge_cases_mixed_case_root_vs_section_and_noncwd_schema(tmp_path: Path) -> None:
    """F-13, F-14, F-15: Mixed-case custom section, root-vs-section same filename, non-CWD schema."""
    _, wiki_root = _setup_v3_wiki(tmp_path)

    # F-14: mixed-case custom section directory (Notes/doc.md) does not crash relative_to
    _write_leaf(wiki_root, "Notes/doc.md", "Mixed Case Note", "Note summary", doc_type="topic")
    regenerate_index_navigation(wiki_root, rebuild=True)
    assert (wiki_root / "Notes" / "INDEX.md").is_file()
    assert "- [Mixed Case Note](doc.md) — Note summary" in (wiki_root / "Notes" / "INDEX.md").read_text(encoding="utf-8")

    # F-13: root overview.md vs features/overview.md prefers section file during features/INDEX.md merge
    _write_leaf(wiki_root, "overview.md", "Root Wrong Title", "ROOT WRONG", doc_type="topic")
    _write_leaf(wiki_root, "features/overview.md", "Feature Right Title", "FEATURE RIGHT")
    o_base = tmp_path / "o_base.md"
    o_ours = tmp_path / "o_ours.md"
    o_theirs = tmp_path / "o_theirs.md"
    o_base.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n- [Old](overview.md) — OLD\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    o_ours.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n- [Ours](overview.md) — OURS\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    o_theirs.write_text(
        "---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-02\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n- [Theirs](overview.md) — THEIRS\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    assert merge_index_files(o_base, o_ours, o_theirs, wiki_root=wiki_root) == 0
    assert "- [Feature Right Title](overview.md) — FEATURE RIGHT" in o_ours.read_text(encoding="utf-8")

    # F-15: non-CWD validate_article_content on index file honors wiki_root's unknown_key_policy: warn
    (wiki_root / "SCHEMA.md").write_text(
        "---\ntype: schema\nprofile: software\nschema_version: 3\n"
        "index_layout: hierarchical\nunknown_key_policy: warn\nlast_updated: 2026-12-01\n---\n\n# Wiki schema\n",
        encoding="utf-8",
        newline="\n",
    )
    clear_schema_cache()
    idx_with_unknown = (
        "---\ntype: navigation\nindex_kind: section\nsection: features\n"
        "custom_extra: allowed_under_warn\nlast_updated: 2026-12-01\n---\n\n"
        "# Features index\n\n## Quick navigation\n\n*No registered articles.*\n\n[← Back to Index](../INDEX.md)\n"
    )
    validated = validate_article_content("features/INDEX.md", idx_with_unknown, wiki_root=wiki_root)
    assert "custom_extra: allowed_under_warn" in validated


def test_orient_total_chars_respects_budget_with_manifest_overflow(tmp_path: Path) -> None:
    """Verify orient() reserves tail budget so total payload stays <= MAX_ORIENT_INLINE_CHARS."""
    from brain79.core.orient import MAX_ORIENT_INLINE_CHARS, orient

    project_root, wiki_root = _setup_v3_wiki(tmp_path)
    src_file = project_root / "src" / "shared.py"
    src_file.parent.mkdir(parents=True, exist_ok=True)
    src_file.write_text("def shared():\n    return 1\n", encoding="utf-8")

    # Create 40 governing articles (~2.2 KB each) so Signal 1 exceeds 64 KB and triggers manifest
    filler = "Detailed architecture guidance for shared settlement pipeline. " * 30
    for i in range(40):
        (wiki_root / "features" / f"feat_{i:02d}.md").write_text(
            f"---\ntype: feature\nsummary: feature {i:02d} overview\n"
            f"status: shipped\nversion: 0.20.0\napplies_to:\n  - src/shared.py\n"
            f"last_updated: 2026-12-01\n---\n\n# Feature {i:02d}\n\n## Overview\n\n{filler}\n\n[← Back to Index](../INDEX.md)\n",
            encoding="utf-8",
            newline="\n",
        )
    regenerate_index_navigation(wiki_root, rebuild=True)

    out = orient(
        task="Inspect shared settlement pipeline",
        paths=["src/shared.py"],
        wiki_root=wiki_root,
    )
    assert "## 🚨 Mandatory Reading Manifest" in out
    assert len(out) <= MAX_ORIENT_INLINE_CHARS, f"orient len={len(out)} exceeded {MAX_ORIENT_INLINE_CHARS}"
    assert (len(out) + 3) // 4 <= 16_000


def test_rollback_skips_unmodified_readonly_section_and_cleans_new_sibling_index(tmp_path: Path) -> None:
    """Q-1: Read-only existing section dir (0555) must not block cleanup of new sibling index or restore."""
    import os

    _, wiki_root = _setup_v3_wiki(tmp_path)
    _write_leaf(wiki_root, "topics/existing.md", "Existing", "Existing topic", doc_type="topic")
    regenerate_index_navigation(wiki_root, rebuild=True)

    orig_root_index = (wiki_root / "INDEX.md").read_bytes()
    orig_topics_index = (wiki_root / "topics" / "INDEX.md").read_bytes()
    orig_reg_bytes = (wiki_root / ".navigation_registry.json").read_bytes()
    drift_lock_path = wiki_root / "drift.lock"
    orig_drift_bytes = drift_lock_path.read_bytes() if drift_lock_path.is_file() else None

    def _partial_fail_regen(w_root: Path, *, rebuild: bool = False) -> str:
        # Modify root INDEX.md and create new changelog/INDEX.md before hitting PermissionError on topics/
        (w_root / "INDEX.md").write_text("CORRUPTED\n", encoding="utf-8", newline="\n")
        (w_root / "changelog").mkdir(parents=True, exist_ok=True)
        (w_root / "changelog" / "INDEX.md").write_text("NEW SIBLING\n", encoding="utf-8", newline="\n")
        raise PermissionError(13, "Permission denied", str(w_root / "topics" / "INDEX.md"))

    changelog_content = (
        "---\ntype: changelog\nsummary: v1 release\nversion: 1.0.0\ndate: 2026-12-01\nlast_updated: 2026-12-01\n---\n\n"
        "# v1-0-0\n\n## Overview\n\nRelease.\n"
    )

    topics_dir = wiki_root / "topics"
    try:
        os.chmod(topics_dir, 0o555)

        # 1. commit_session()
        with patch.object(sc_mod, "regenerate_index_navigation", side_effect=_partial_fail_regen):
            with pytest.raises(PermissionError):
                commit_session(
                    writes=[{"path": "changelog/v1-0-0.md", "content": changelog_content}],
                    allow_partial_ripple=True,
                    wiki_root=wiki_root,
                )

        assert (wiki_root / "INDEX.md").read_bytes() == orig_root_index
        assert (wiki_root / "topics" / "INDEX.md").read_bytes() == orig_topics_index
        assert (wiki_root / ".navigation_registry.json").read_bytes() == orig_reg_bytes
        if orig_drift_bytes is None:
            assert not drift_lock_path.exists()
        else:
            assert drift_lock_path.read_bytes() == orig_drift_bytes
        assert not (wiki_root / "changelog" / "INDEX.md").exists()
        assert not (wiki_root / "changelog" / "v1-0-0.md").exists()

        # 2. write_many_articles()
        with patch.object(nav_mod, "regenerate_index_navigation", side_effect=_partial_fail_regen):
            with pytest.raises(PermissionError):
                write_many_articles(
                    [{"path": "changelog/v1-0-1.md", "content": changelog_content}],
                    wiki_root=wiki_root,
                )

        assert (wiki_root / "INDEX.md").read_bytes() == orig_root_index
        assert (wiki_root / "topics" / "INDEX.md").read_bytes() == orig_topics_index
        assert (wiki_root / ".navigation_registry.json").read_bytes() == orig_reg_bytes
        if orig_drift_bytes is None:
            assert not drift_lock_path.exists()
        else:
            assert drift_lock_path.read_bytes() == orig_drift_bytes
        assert not (wiki_root / "changelog" / "INDEX.md").exists()
        assert not (wiki_root / "changelog" / "v1-0-1.md").exists()
    finally:
        os.chmod(topics_dir, 0o755)
