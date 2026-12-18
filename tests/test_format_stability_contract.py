"""Golden format-stability contract tests for SPEC-019 (AC-9 & AC-10)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from brain79.core.doctor import run_doctor
from brain79.core.frontmatter import (
    CURRENT_SCHEMA_VERSION,
    SchemaConfigError,
    clear_schema_cache,
    dump_frontmatter,
    load_active_schema,
    parse_frontmatter,
)
from brain79.core.init_project import init_project, sync_schema_file, update_project
from conftest import strip_seeded_foundational_articles
from brain79.core.lint import collect_wiki_lint_results
from brain79.core.migration import migrate_wiki
from brain79.core.navigation import merge_index_files, regenerate_index_navigation
from brain79.core.orient import orient
from brain79.core.session_commit import commit_session
from brain79.core.wiki import write_article

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_cli(cwd: Path, *args: str, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-m", "brain79", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _downgrade_init_wiki_to_v3(wiki_root: Path) -> None:
    """SPEC-202612 S2: fresh wikis are born at v4; legacy handoff-module
    behavior is exercised on a downgraded v3 wiki (dual-read) instead."""
    schema_path = wiki_root / "SCHEMA.md"
    meta, body = parse_frontmatter(schema_path.read_text(encoding="utf-8"))
    meta["schema_version"] = 3
    meta["handoff_layout"] = "scoped"
    schema_path.write_text(dump_frontmatter(meta, body), encoding="utf-8", newline="\n")
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / ".gitkeep").touch(exist_ok=True)
    clear_schema_cache()


def _git_init_and_commit(repo: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)


# ---------------------------------------------------------------------------
# AC-10 / R-2.1: brain79 init v3 defaults
# ---------------------------------------------------------------------------


def test_init_defaults_to_schema_version_4(tmp_path: Path) -> None:
    """Fresh init_project() emits schema_version: 4 (SPEC-202612 S2/C-4), hierarchical, strict, no handoff_layout."""
    for profile, enforcement in [("software", "strict"), ("software", "balanced"), ("general", "strict")]:
        proj = tmp_path / f"{profile}_{enforcement}"
        proj.mkdir()
        init_project(proj, profile=profile, enforcement=enforcement, auto_git_init=False)
        clear_schema_cache()
        wiki_root = proj / ".brain-79"
        schema_text = (wiki_root / "SCHEMA.md").read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(schema_text)
        assert meta["schema_version"] == CURRENT_SCHEMA_VERSION == 4
        assert meta["index_layout"] == "hierarchical"
        assert meta["unknown_key_policy"] == "strict"
        assert "handoff_layout" not in meta
        assert meta["enforcement"] == enforcement

        active = load_active_schema(wiki_root)
        assert active.schema_version == 4
        assert active.index_layout == "hierarchical"
        assert active.handoff_layout == "scoped"  # retained internal dual-read default (S2)
        # Dual-read retention (S2): built-in registration stays so legacy
        # v3 files validate; templates/writers no longer advertise it.

        ga = (wiki_root / ".gitattributes").read_text(encoding="utf-8")
        assert "INDEX.md merge=brain79-index" in ga
        assert "*/INDEX.md merge=brain79-index" in ga
        assert "*/INDEX-[0-9a-f].md merge=brain79-index" in ga


# ---------------------------------------------------------------------------
# AC-9: Scoped handoffs, traversal sanitization, worktree_id, recency, purge
# ---------------------------------------------------------------------------


def test_scoped_handoff_write_and_traversal_sanitization(tmp_path: Path) -> None:
    """SPEC-202612 S4/C-8 conversion: the handoff write module is deleted.

    A legacy scoped handoff file seeded directly on a v3 wiki must not be
    surfaced by orient, and the retired handoff-write/handoff-read CLI
    subcommands remain unknown commands (exit 2).
    """
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"
    _downgrade_init_wiki_to_v3(wiki_root)

    scoped = wiki_root / "handoffs" / "agent-escape" / "handoff-2026-12-01-000000-000-abcd.md"
    scoped.parent.mkdir(parents=True, exist_ok=True)
    scoped.write_text(
        "---\n"
        "type: handoff\n"
        "schema_version: 2\n"
        "summary: Scoped handoff test\n"
        "session_type: feature\n"
        "previous_ref: none\n"
        "agent_id: agent/../../escape\n"
        "last_updated: 2026-12-01\n"
        "---\n\n"
        "# Scoped handoff test\n\nImplemented feature X. Run pytest.\n",
        encoding="utf-8",
    )
    assert scoped.is_file()

    proc_w = _run_cli(proj, "handoff-write", "--session-type", "feature")
    assert proc_w.returncode == 2, proc_w.stderr
    assert "Unknown command" in proc_w.stderr

    proc_r = _run_cli(proj, "handoff-read", "--agent-id", "cli_worker/01")
    assert proc_r.returncode == 2, proc_r.stderr
    assert "Unknown command" in proc_r.stderr

    proc_o = _run_cli(proj, "orient", env_extra={"BRAIN79_AGENT_ID": "agent/../../escape"})
    assert proc_o.returncode == 0, proc_o.stderr
    assert "Scoped handoff test" not in proc_o.stdout
    assert "Active handoff state" not in proc_o.stdout


def test_purge_handoffs_and_doctor_hygiene_recursive(tmp_path: Path) -> None:
    """SPEC-202612 S4/C-8+C-7 conversion: purge_handoffs is deleted with the
    handoff module. Nested legacy handoff files seeded directly on a v3
    wiki yield exactly one legacy_schema_migration warning from doctor,
    and a read-only doctor run leaves the tree untouched (removal happens
    only via the C-6 migrate path, covered by the migrate tests)."""
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"
    _downgrade_init_wiki_to_v3(wiki_root)

    rel1 = "handoffs/alpha/handoff-2026-12-01-000000-000-abcd.md"
    seeded = wiki_root / rel1
    seeded.parent.mkdir(parents=True, exist_ok=True)
    seeded.write_text(
        "---\ntype: handoff\nsummary: Agent 1\nsession_type: feature\nprevious_ref: none\nlast_updated: 2026-12-01\n---\n\n# Agent 1\n",
        encoding="utf-8",
    )
    stray = wiki_root / "handoffs" / "alpha" / "stray.txt"
    stray.write_text("stray", encoding="utf-8")

    doc = run_doctor(proj)
    hygiene = [c for c in doc.checks if c.category == "legacy_schema_migration"]
    assert len(hygiene) == 1 and hygiene[0].status == "warning"
    assert "migrate" in f"{hygiene[0].message} {hygiene[0].actionable or ''}".lower()

    # Read-only doctor does not delete or move legacy files.
    assert seeded.is_file()
    assert stray.is_file()
    assert (wiki_root / "handoffs" / ".gitkeep").is_file()


def test_migrate_dry_run_and_lossless_cross_day_idempotent_apply(tmp_path: Path) -> None:
    """brain79 migrate dry-run is zero-mutation; --apply is lossless and byte-identical across days."""
    proj = tmp_path / "v2_repo"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"

    # Downgrade to realistic schema_version: 2 flat repo with custom extensions & flat handoff
    custom_schema = dump_frontmatter(
        {
            "profile": "software",
            "schema_version": 2,
            "enforcement": "balanced",
            "backlink_label": "← Return to Hub",
            "index_max_lines": 100,
            "custom_types": {"runbook": {"dir": "runbooks", "required": ["summary"]}},
            "merge_queue": {"mode": "squash", "max_retries": 2},
            "x_org": {"team": "platform"},
            "last_updated": "2026-11-01",
        },
        "# Brain-79 — Wiki schema\n\n## Quick navigation\n\n## Project-specific schema extensions\n\n- Custom rule preserved.\n",
    )
    (wiki_root / "SCHEMA.md").write_text(custom_schema, encoding="utf-8", newline="\n")
    (wiki_root / ".gitattributes").write_text("INDEX.md merge=brain79-index\n", encoding="utf-8", newline="\n")
    (wiki_root / ".gitignore").write_text("*.lock\n", encoding="utf-8", newline="\n")
    clear_schema_cache()

    (proj / "src").mkdir()
    (proj / "src" / "app.py").write_text("def run() -> int:\n    return 1\n", encoding="utf-8")
    write_article(
        "features/auth.md",
        dump_frontmatter(
            {
                "type": "feature",
                "summary": "Auth feature",
                "status": "shipped",
                "version": "1.0.0",
                "applies_to": ["src/app.py"],
                "x_meta": {"owner": "sec", "tier": 1},
                "last_updated": "2026-11-01",
            },
            "# Auth\n\n## Overview\n\nAuth details.\n\n[← Return to Hub](../INDEX.md)\n",
        ),
        wiki_root=wiki_root,
    )
    flat_handoff = wiki_root / "handoffs" / "handoff-2026-11-01-100000-000.md"
    flat_handoff.parent.mkdir(parents=True, exist_ok=True)
    flat_handoff.write_text("---\ntype: handoff\nsession_type: feature\nprevious_ref: none\nlast_updated: 2026-11-01\n---\n\n# Handoff\n", encoding="utf-8")
    flat_handoff_bytes = flat_handoff.read_bytes()
    drift_lock_before = (wiki_root / "drift.lock").read_text(encoding="utf-8")

    # Dry-run: reports planned transitions, zero disk mutations
    schema_before = (wiki_root / "SCHEMA.md").read_text(encoding="utf-8")
    dry_report = migrate_wiki(wiki_root, dry_run=True)
    assert "DRY RUN" in dry_report
    assert "SCHEMA.md" in dry_report
    assert ".gitattributes" in dry_report
    assert ".gitignore" in dry_report
    assert (wiki_root / "SCHEMA.md").read_text(encoding="utf-8") == schema_before
    assert not (wiki_root / "features" / "INDEX.md").exists()

    # Pass 1: apply
    apply_report = migrate_wiki(wiki_root, dry_run=False)
    assert "APPLIED" in apply_report

    schema_after_1 = (wiki_root / "SCHEMA.md").read_text(encoding="utf-8")
    s_meta, s_body = parse_frontmatter(schema_after_1)
    assert s_meta["schema_version"] == 4
    assert s_meta["index_layout"] == "hierarchical"
    assert "handoff_layout" not in s_meta
    assert s_meta["unknown_key_policy"] == "strict"
    assert s_meta["enforcement"] == "balanced"
    assert s_meta["backlink_label"] == "← Return to Hub"
    assert s_meta["index_max_lines"] == 100
    assert s_meta["merge_queue"] == {"mode": "squash", "max_retries": 2}
    assert s_meta["x_org"] == {"team": "platform"}
    assert "## Project-specific schema extensions" in s_body
    assert "- Custom rule preserved." in s_body

    assert (wiki_root / "features" / "INDEX.md").is_file()
    assert (wiki_root / "drift.lock").read_text(encoding="utf-8") == drift_lock_before
    # SPEC-202612 S3/C-6: the legacy file is preserved verbatim under
    # _raw/sessions/ and the handoffs/ tree is removed after the copy.
    assert not flat_handoff.exists()
    preserved = wiki_root / "_raw" / "sessions" / "handoff-2026-11-01-100000-000.md"
    assert preserved.read_bytes() == flat_handoff_bytes
    auth_meta, _ = parse_frontmatter((wiki_root / "features" / "auth.md").read_text(encoding="utf-8"))
    assert auth_meta["x_meta"] == {"owner": "sec", "tier": 1}

    ga_text = (wiki_root / ".gitattributes").read_text(encoding="utf-8")
    assert "*/INDEX.md merge=brain79-index" in ga_text
    assert "*/INDEX-[0-9a-f].md merge=brain79-index" in ga_text
    gi_text = (wiki_root / ".gitignore").read_text(encoding="utf-8")
    assert "!drift.lock" in gi_text

    lint_proc = _run_cli(proj, "lint", "--strict")
    assert lint_proc.returncode == 0, lint_proc.stdout + lint_proc.stderr

    # Pass 2 on a simulated next calendar day -> strict byte-identical no-op
    snapshot_files = {
        p.relative_to(wiki_root).as_posix(): p.read_bytes()
        for p in sorted(wiki_root.rglob("*"))
        if p.is_file() and ".locks" not in p.parts
    }
    tomorrow = datetime.now(UTC) + timedelta(days=1)
    with patch("brain79.core.init_project.datetime") as mock_dt1, patch("brain79.core.migration.datetime") as mock_dt2:
        mock_dt1.now.return_value = tomorrow
        mock_dt2.now.return_value = tomorrow
        mock_dt2.fromtimestamp = datetime.fromtimestamp
        pass2_report = migrate_wiki(wiki_root, dry_run=False)

    assert "## Changes (0)" in pass2_report
    for rel_p, old_bytes in snapshot_files.items():
        assert (wiki_root / rel_p).read_bytes() == old_bytes, f"File mutated on idempotent pass 2: {rel_p}"


def test_doctor_and_orient_schema_version_skew(tmp_path: Path) -> None:
    """doctor and orient() warn when schema_version < 3, info when > 3, and doctor --fix upgrades."""
    proj = tmp_path / "skew_repo"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"
    (wiki_root / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 2\nenforcement: strict\nlast_updated: 2026-11-01\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    clear_schema_cache()

    ori = orient(wiki_root=wiki_root)
    assert "schema_version" in ori.lower() and ("3" in ori or "migrate" in ori.lower())

    doc = run_doctor(proj)
    proto = [c for c in doc.checks if c.category == "protocol_sync"]
    assert proto and proto[0].status == "warning"
    assert "schema_version 2" in proto[0].message

    doc_fix = run_doctor(proj, fix=True, force=True)
    assert doc_fix.exit_code == 0
    s_meta, _ = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    assert s_meta["schema_version"] == 4
    assert "handoff_layout" not in s_meta


def test_v2_dual_read_and_v3_hierarchical_golden_contract(tmp_path: Path) -> None:
    """Verify v2 flat dual-read, v3 hierarchical + sharded + merge driver golden contract."""
    # 1. v2 flat dual-read
    v2_proj = tmp_path / "v2"
    v2_proj.mkdir()
    init_project(v2_proj, profile="software", auto_git_init=False)
    v2_wiki = v2_proj / ".brain-79"
    # Restore the empty-wiki precondition this v2-flat contract was written against
    # (seeded hierarchical section indexes are orphans under the v2 flat layout).
    strip_seeded_foundational_articles(v2_wiki)
    (v2_wiki / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 2\nenforcement: strict\nlast_updated: 2026-11-01\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    clear_schema_cache()
    (v2_proj / "src").mkdir()
    (v2_proj / "src" / "legacy.py").write_text("x = 1\n", encoding="utf-8")
    write_article(
        "features/legacy_feat.md",
        "---\ntype: feature\nsummary: v2 feature\nstatus: shipped\nversion: 1.0.0\napplies_to:\n  - src/legacy.py\nlast_updated: 2026-12-01\n---\n\n# Legacy Feat\n\n## Overview\n\nV2.\n\n[← Back to Index](../INDEX.md)\n",
        wiki_root=v2_wiki,
    )
    assert not (v2_wiki / "features" / "INDEX.md").exists()
    lint_proc = _run_cli(v2_proj, "lint", "--strict")
    assert lint_proc.returncode == 0, lint_proc.stdout + lint_proc.stderr
    drift_lock = json.loads((v2_wiki / "drift.lock").read_text(encoding="utf-8"))
    assert drift_lock["version"] == "2.0"
    assert "features/legacy_feat.md" in drift_lock["articles"]
    entry = drift_lock["articles"]["features/legacy_feat.md"]
    assert set(entry.keys()) >= {"digest", "count", "targets"}

    # 2. v3 hex-sharded index structure
    v3_proj = tmp_path / "v3_sharded"
    v3_proj.mkdir()
    init_project(v3_proj, profile="software", auto_git_init=False)
    v3_wiki = v3_proj / ".brain-79"
    (v3_wiki / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 3\nindex_layout: hierarchical\nindex_max_lines: 50\nlast_updated: 2026-12-01\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    clear_schema_cache()
    (v3_wiki / "features").mkdir(parents=True, exist_ok=True)
    for idx in range(32):
        (v3_wiki / "features" / f"feat_{idx:02d}.md").write_text(
            f"---\ntype: feature\nsummary: feat {idx}\nstatus: planned\nversion: 1.0.0\nlast_updated: 2026-12-01\n---\n\n# Feat {idx:02d}\n\n## Overview\n\nBody.\n\n[← Back to Index](../INDEX.md)\n",
            encoding="utf-8",
        )
    regenerate_index_navigation(v3_wiki, rebuild=True)
    hub_meta, _ = parse_frontmatter((v3_wiki / "features" / "INDEX.md").read_text(encoding="utf-8"))
    assert hub_meta["index_kind"] == "section_hub"
    shards = sorted((v3_wiki / "features").glob("INDEX-[0-9a-f].md"))
    assert len(shards) >= 1
    shard_meta, _ = parse_frontmatter(shards[0].read_text(encoding="utf-8"))
    assert shard_meta["index_kind"] == "shard"

    # 3. 3-way merge driver: empty %O shard add/add + root additive delta + section vs hub fail-closed
    base = tmp_path / "base.md"
    ours = tmp_path / "ours.md"
    theirs = tmp_path / "theirs.md"
    base.write_text("", encoding="utf-8")
    ours.write_text(
        "---\ntype: navigation\nindex_kind: shard\nsection: features\nshard: \"a\"\nlast_updated: 2026-12-01\n---\n\n# Features index (shard a)\n\n## Quick navigation\n\n- [Alpha](alpha.md) — alpha\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    theirs.write_text(
        "---\ntype: navigation\nindex_kind: shard\nsection: features\nshard: \"a\"\nlast_updated: 2026-12-01\n---\n\n# Features index (shard a)\n\n## Quick navigation\n\n- [Beta](beta.md) — beta\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    assert merge_index_files(base, ours, theirs) == 0
    merged = ours.read_text(encoding="utf-8")
    assert "[Alpha](alpha.md)" in merged and "[Beta](beta.md)" in merged

    # Root additive count delta: 40->41 + 40->41 = 42
    r_base = tmp_path / "r_base.md"
    r_ours = tmp_path / "r_ours.md"
    r_theirs = tmp_path / "r_theirs.md"
    r_base.write_text("---\ntype: navigation\nindex_kind: root\nlast_updated: 2026-12-01\n---\n\n# Project index\n\n## Quick navigation\n\n- [Features](features/INDEX.md) (40 articles) — feature specs\n", encoding="utf-8")
    r_ours.write_text("---\ntype: navigation\nindex_kind: root\nlast_updated: 2026-12-01\n---\n\n# Project index\n\n## Quick navigation\n\n- [Features](features/INDEX.md) (41 articles) — feature specs\n", encoding="utf-8")
    r_theirs.write_text("---\ntype: navigation\nindex_kind: root\nlast_updated: 2026-12-02\n---\n\n# Project index\n\n## Quick navigation\n\n- [Features](features/INDEX.md) (41 articles) — feature specs\n", encoding="utf-8")
    assert merge_index_files(r_base, r_ours, r_theirs) == 0
    assert "(42 articles)" in r_ours.read_text(encoding="utf-8")

    # section vs section_hub mismatch fails closed (exit 1 with conflict markers)
    m_base = tmp_path / "m_base.md"
    m_ours = tmp_path / "m_ours.md"
    m_theirs = tmp_path / "m_theirs.md"
    m_base.write_text("---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n# Features index\n\n## Quick navigation\n\n- [A](a.md) — A\n\n[← Back to Index](../INDEX.md)\n", encoding="utf-8")
    m_ours.write_text("---\ntype: navigation\nindex_kind: section\nsection: features\nlast_updated: 2026-12-01\n---\n\n# Features index\n\n## Quick navigation\n\n- [A](a.md) — A\n\n[← Back to Index](../INDEX.md)\n", encoding="utf-8")
    m_theirs.write_text("---\ntype: navigation\nindex_kind: section_hub\nsection: features\nlast_updated: 2026-12-02\n---\n\n# Features index\n\n## Quick navigation\n\n- [Shard 0](INDEX-0.md) (10 articles)\n\n[← Back to Index](../INDEX.md)\n", encoding="utf-8")
    assert merge_index_files(m_base, m_ours, m_theirs) == 1
    assert "<<<<<<< ours" in m_ours.read_text(encoding="utf-8")


def test_v99_forward_compat_all_12_mutators_fail_closed(tmp_path: Path) -> None:
    """schema_version: 99 fails closed (exit 1) across all 12 mutating CLI entry points."""
    proj = tmp_path / "v99"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"
    (wiki_root / "SCHEMA.md").write_text(
        "---\ntype: schema\nprofile: software\nschema_version: 99\nlast_updated: 2026-12-01\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    clear_schema_cache()

    draft = proj / "draft.md"
    draft.write_text("---\ntype: topic\nsummary: s\nlast_updated: 2026-12-01\n---\n\n# T\n\n## Overview\n\nBody.\n", encoding="utf-8")
    batch = proj / "batch.json"
    batch.write_text(json.dumps([{"path": "topics/t.md", "content": draft.read_text(encoding="utf-8")}]), encoding="utf-8")
    raw_in = proj / "raw.txt"
    raw_in.write_text("Raw note", encoding="utf-8")

    commit_file = proj / "commit.json"
    commit_file.write_text(
        json.dumps(
            {
                "session_summary": "x",
                "handoff": {
                    "session_type": "feature",
                    "summary": "x",
                    "completed_work": ["a"],
                    "pending_work": ["b"],
                    "boot_instruction": "c",
                    "wiki_deviation_justification": "d",
                },
            }
        ),
        encoding="utf-8",
    )

    mutators: list[tuple[str, ...]] = [
        ("session-commit", "--file", str(commit_file)),
        ("edit", "topics/t.md", "--old", "a", "--new", "b"),
        ("write", "topics/t.md", "--content-file", str(draft)),
        ("write-many", "--file", str(batch)),
        # SPEC-202612 S1/C-3: handoff-write/handoff-purge are unknown commands
        # (exit 2, covered by test_handoff_removal AC-3), not mutators.
        ("ingest", "--session-summary-file", str(raw_in)),
        ("navigate", "--regenerate"),
        ("migrate", "--apply"),
        ("update-project",),
        ("doctor", "--fix"),
        ("init", "--upgrade", "--no-git"),
    ]
    for args in mutators:
        proc = _run_cli(proj, *args)
        assert proc.returncode == 1, f"Mutator {args[0]} did not fail closed (rc={proc.returncode}): {proc.stdout}\n{proc.stderr}"


def test_adr_024_published_and_valid() -> None:
    """ADR-024 exists, is accepted, <=20KB, and documents all R-4.1 frozen artifacts & policies."""
    adr_path = REPO_ROOT / ".brain-79" / "decisions" / "adr-024-on-disk-format-stability-and-hierarchical-index.md"
    assert adr_path.is_file(), "ADR-024 missing"
    raw = adr_path.read_text(encoding="utf-8")
    assert len(raw.encode("utf-8")) <= 20 * 1024
    meta, body = parse_frontmatter(raw)
    assert meta["type"] == "decision"
    assert meta["status"] == "accepted"
    assert "drift.lock" in body and "H-6" in body
    assert "schema_version" in body and "x_*" in body
    assert "migrate --apply" in body


# ---------------------------------------------------------------------------
# Cycle 1 regressions: F-17, F-18, F-19, F-20
# ---------------------------------------------------------------------------


def _make_v2_flat_repo_with_article(proj: Path) -> Path:
    proj.mkdir(parents=True, exist_ok=True)
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"
    (wiki_root / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 2\nenforcement: strict\nlast_updated: 2026-11-01\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    clear_schema_cache()
    (proj / "src").mkdir(exist_ok=True)
    (proj / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    write_article(
        "features/auth.md",
        "---\ntype: feature\nsummary: auth\nstatus: shipped\nversion: 1.0.0\napplies_to:\n  - src/app.py\nlast_updated: 2026-11-01\n---\n\n# Auth\n\n## Overview\n\nAuth.\n\n[← Back to Index](../INDEX.md)\n",
        wiki_root=wiki_root,
    )
    assert not (wiki_root / "features" / "INDEX.md").exists()
    return wiki_root


def test_f17_update_project_and_doctor_fix_upgrade_v2_flat_to_hierarchical(tmp_path: Path) -> None:
    """F-17: update_project() and run_doctor(fix=True) regenerate hierarchical indexes when upgrading v2->v3."""
    p1 = tmp_path / "via_update"
    w1 = _make_v2_flat_repo_with_article(p1)
    update_project(p1, dry_run=False)
    root_meta1, _ = parse_frontmatter((w1 / "INDEX.md").read_text(encoding="utf-8"))
    assert root_meta1["index_kind"] == "root"
    assert (w1 / "features" / "INDEX.md").is_file()
    assert "## Changes (0)" in migrate_wiki(w1, dry_run=False)

    p2 = tmp_path / "via_doctor"
    w2 = _make_v2_flat_repo_with_article(p2)
    rep = run_doctor(p2, fix=True, force=True)
    assert rep.exit_code == 0
    root_meta2, _ = parse_frontmatter((w2 / "INDEX.md").read_text(encoding="utf-8"))
    assert root_meta2["index_kind"] == "root"
    assert (w2 / "features" / "INDEX.md").is_file()
    assert "## Changes (0)" in migrate_wiki(w2, dry_run=False)


