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
    CURRENT_HANDOFF_SCHEMA_VERSION,
    CURRENT_SCHEMA_VERSION,
    SchemaConfigError,
    clear_schema_cache,
    dump_frontmatter,
    load_active_schema,
    parse_frontmatter,
)
from brain79.core.handoff import (
    _has_recent_wiki_writes,
    _resolve_handoff_path,
    purge_handoffs,
    read_handoff,
    write_handoff,
)
from brain79.core.handoff_freshness import compute_handoff_freshness, compute_wiki_digest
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


def _git_init_and_commit(repo: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)


# ---------------------------------------------------------------------------
# AC-10 / R-2.1: brain79 init v3 defaults
# ---------------------------------------------------------------------------


def test_init_defaults_to_schema_version_3(tmp_path: Path) -> None:
    """Fresh init_project() emits schema_version: 3, hierarchical, strict, scoped."""
    for profile, enforcement in [("software", "strict"), ("software", "balanced"), ("general", "strict")]:
        proj = tmp_path / f"{profile}_{enforcement}"
        proj.mkdir()
        init_project(proj, profile=profile, enforcement=enforcement, auto_git_init=False)
        clear_schema_cache()
        wiki_root = proj / ".brain-79"
        schema_text = (wiki_root / "SCHEMA.md").read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(schema_text)
        assert meta["schema_version"] == CURRENT_SCHEMA_VERSION == 3
        assert meta["index_layout"] == "hierarchical"
        assert meta["unknown_key_policy"] == "strict"
        assert meta["handoff_layout"] == "scoped"
        assert meta["enforcement"] == enforcement

        active = load_active_schema(wiki_root)
        assert active.schema_version == 3
        assert active.index_layout == "hierarchical"
        assert active.handoff_layout == "scoped"

        ga = (wiki_root / ".gitattributes").read_text(encoding="utf-8")
        assert "INDEX.md merge=brain79-index" in ga
        assert "*/INDEX.md merge=brain79-index" in ga
        assert "*/INDEX-[0-9a-f].md merge=brain79-index" in ga


# ---------------------------------------------------------------------------
# AC-9: Scoped handoffs, traversal sanitization, worktree_id, recency, purge
# ---------------------------------------------------------------------------


def test_scoped_handoff_write_and_traversal_sanitization(tmp_path: Path) -> None:
    """write_handoff() writes scoped schema_version: 2 files and sanitizes traversal."""
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"

    rel = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Scoped handoff test",
        completed_work=["Implemented feature X"],
        pending_work=["Add tests"],
        boot_instruction="Run pytest",
        wiki_deviation_justification="No code changes yet",
        agent_id="agent/../../escape",
        wiki_root=wiki_root,
    )
    assert re.fullmatch(
        r"handoffs/agent-escape/handoff-\d{4}-\d{2}-\d{2}-\d{6}-\d{3}-[0-9a-f]{4}\.md",
        rel,
    ), f"Unexpected scoped handoff path: {rel}"

    written = wiki_root / rel
    assert written.is_file()
    meta, _ = parse_frontmatter(written.read_text(encoding="utf-8"))
    assert meta["schema_version"] == CURRENT_HANDOFF_SCHEMA_VERSION == 2
    assert meta["agent_id"] == "agent/../../escape"

    # Pure traversal / empty falls back to "default"
    rel_default = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Traversal fallback test",
        completed_work=["Checked fallback"],
        pending_work=["Continue"],
        boot_instruction="Check default",
        wiki_deviation_justification="No code changes yet",
        agent_id="../../..",
        wiki_root=wiki_root,
    )
    assert rel_default.startswith("handoffs/default/handoff-")

    # CLI --agent-id and BRAIN79_AGENT_ID fallback
    summary_f = tmp_path / "cli_sum.txt"
    boot_f = tmp_path / "cli_boot.txt"
    just_f = tmp_path / "cli_just.txt"
    summary_f.write_text("CLI agent handoff", encoding="utf-8")
    boot_f.write_text("Read CLI", encoding="utf-8")
    just_f.write_text("CLI test", encoding="utf-8")
    proc_w = _run_cli(
        proj,
        "handoff-write",
        "--session-type",
        "feature",
        "--summary-file",
        str(summary_f),
        "--completed-work",
        "CLI step",
        "--pending-work",
        "Next step",
        "--boot-instruction-file",
        str(boot_f),
        "--wiki-deviation-justification-file",
        str(just_f),
        "--agent-id",
        "cli_worker/01",
    )
    assert proc_w.returncode == 0, proc_w.stderr
    assert "handoffs/cli_worker-01/handoff-" in proc_w.stdout

    proc_r = _run_cli(proj, "handoff-read", "--agent-id", "cli_worker/01")
    assert proc_r.returncode == 0, proc_r.stderr
    assert "CLI agent handoff" in proc_r.stdout

    proc_o = _run_cli(proj, "orient", env_extra={"BRAIN79_AGENT_ID": "agent/../../escape"})
    assert proc_o.returncode == 0, proc_o.stderr
    assert "Scoped handoff test" in proc_o.stdout


def test_scoped_handoff_worktree_id_and_recency_discovery(tmp_path: Path) -> None:
    """Linked worktrees auto-populate worktree_id; discovery uses recency and prefers agent -> worktree -> branch."""
    main_repo = tmp_path / "main_repo"
    main_repo.mkdir()
    init_project(main_repo, profile="software", auto_git_init=False)

    wt_dir = tmp_path / "wt_alpha"
    wt_dir.mkdir()
    init_project(wt_dir, profile="software", auto_git_init=False)
    # Linked Git worktree marker (.git file pointing via gitdir:)
    gitdir_target = main_repo / ".git" / "worktrees" / "wt_alpha"
    gitdir_target.mkdir(parents=True, exist_ok=True)
    (wt_dir / ".git").write_text(f"gitdir: {gitdir_target.as_posix()}\n", encoding="utf-8")
    wt_wiki = wt_dir / ".brain-79"
    assert (wt_dir / ".git").is_file()

    # Legacy flat handoff (older)
    legacy_path = wt_wiki / "handoffs" / "2026-01-10-120000-legacy.md"
    legacy_path.write_text(
        dump_frontmatter(
            {
                "type": "handoff",
                "session_type": "feature",
                "previous_ref": "none",
                "created_at": "2026-01-10T12:00:00Z",
                "last_updated": "2026-01-10",
                "git_branch": "feat/wt",
                "git_head": "0000000",
                "schema_version": 1,
            },
            "# Handoff — legacy\n\n## Immediate context\n\nLegacy flat handoff.\n",
        ),
        encoding="utf-8",
        newline="\n",
    )

    # Scoped handoff from another agent (newer than legacy, older than wt handoff)
    other_rel = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Other agent handoff",
        completed_work=["Work A"],
        pending_work=["Next A"],
        boot_instruction="Boot A",
        wiki_deviation_justification="Test",
        agent_id="zzz-other",
        worktree_id="wt-other0000000",
        wiki_root=wt_wiki,
    )
    assert other_rel.startswith("handoffs/zzz-other/")

    # Scoped handoff inside linked worktree (no explicit worktree_id -> auto wt-<12-hex>)
    wt_rel = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Worktree auto handoff",
        completed_work=["Work B"],
        pending_work=["Next B"],
        boot_instruction="Boot B",
        wiki_deviation_justification="Test",
        agent_id="aaa-worker",
        wiki_root=wt_wiki,
    )
    wt_meta, _ = parse_frontmatter((wt_wiki / wt_rel).read_text(encoding="utf-8"))
    expected_wt_id = f"wt-{hashlib.sha256(wt_dir.resolve().as_posix().encode('utf-8')).hexdigest()[:12]}"
    assert wt_meta["worktree_id"] == expected_wt_id

    # Explicit legacy flat ref resolution
    resolved_legacy = _resolve_handoff_path("2026-01-10-120000-legacy.md", wiki_root=wt_wiki)
    assert resolved_legacy == legacy_path.resolve()

    # Agent preference overrides newer non-matching handoffs
    resolved_other = _resolve_handoff_path("latest", wiki_root=wt_wiki, agent_id="zzz-other")
    assert resolved_other == (wt_wiki / other_rel).resolve()

    # Without agent_id, inside linked worktree prefers matching worktree_id over non-matching
    resolved_wt = _resolve_handoff_path("latest", wiki_root=wt_wiki)
    assert resolved_wt == (wt_wiki / wt_rel).resolve()


def test_handoff_freshness_ancestor_walk_and_index_exclusion(tmp_path: Path) -> None:
    """compute_handoff_freshness(..., wiki_root=None) walks ancestors to 'handoffs' and ignores is_index_path()."""
    proj = tmp_path / "proj"
    proj.mkdir()
    custom_wiki = proj / "custom_wiki"
    custom_wiki.mkdir()
    (custom_wiki / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 3\nenforcement: strict\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    (custom_wiki / "INDEX.md").write_text("---\ntype: navigation\nlast_updated: 2026-12-01\n---\n\n# Index\n", encoding="utf-8")
    (custom_wiki / "features").mkdir()
    auth_file = custom_wiki / "features" / "auth.md"
    auth_file.write_text(
        "---\ntype: feature\nsummary: auth\nstatus: shipped\nversion: 1.0.0\nlast_updated: 2026-12-01\n---\n\n# Auth\n\n## Overview\n\nAuth.\n",
        encoding="utf-8",
    )
    past = datetime.now(UTC).timestamp() - 10.0
    os.utime(auth_file, (past, past))
    os.utime(custom_wiki / "SCHEMA.md", (past, past))
    os.utime(custom_wiki / "INDEX.md", (past, past))
    clear_schema_cache()

    rel = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Custom wiki root handoff",
        completed_work=["Auth docs"],
        pending_work=["None"],
        boot_instruction="Check auth",
        wiki_deviation_justification="Test",
        agent_id="custom_agent",
        wiki_root=custom_wiki,
    )
    handoff_file = custom_wiki / rel

    digest_before = compute_wiki_digest(custom_wiki)
    # Regenerating hierarchical indexes must not change wiki_digest or freshness
    regenerate_index_navigation(custom_wiki)
    assert (custom_wiki / "features" / "INDEX.md").is_file()
    digest_after = compute_wiki_digest(custom_wiki)
    assert digest_before == digest_after

    freshness = compute_handoff_freshness(handoff_file, wiki_root=None)
    assert freshness.state == "fresh"
    assert freshness.changed_wiki_articles == []
    assert _has_recent_wiki_writes(custom_wiki) is False


def test_purge_handoffs_and_doctor_hygiene_recursive(tmp_path: Path) -> None:
    """purge_handoffs(apply=True) cleans nested scopes, stray files, locks, and preserves .gitkeep."""
    proj = tmp_path / "proj"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"

    rel1 = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Agent 1",
        completed_work=["A"],
        pending_work=["B"],
        boot_instruction="C",
        wiki_deviation_justification="D",
        agent_id="alpha",
        wiki_root=wiki_root,
    )
    stray = wiki_root / "handoffs" / "alpha" / "stray.txt"
    stray.write_text("stray", encoding="utf-8")
    lock_file = wiki_root / ".locks" / "handoffs__alpha__test.lock"
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text("", encoding="utf-8")

    # Doctor sees the nested handoff
    doc = run_doctor(proj)
    hygiene = [c for c in doc.checks if c.category == "handoff_hygiene"]
    assert hygiene and "1 total handoffs" in hygiene[0].message

    dry_rep = purge_handoffs(wiki_root, apply=False)
    assert "DRY RUN" in dry_rep
    assert rel1 in dry_rep
    assert "handoffs/alpha/stray.txt" in dry_rep
    assert (wiki_root / rel1).is_file()

    apply_rep = purge_handoffs(wiki_root, apply=True)
    assert "APPLIED" in apply_rep
    assert not (wiki_root / rel1).exists()
    assert not stray.exists()
    assert not (wiki_root / "handoffs" / "alpha").exists()
    assert not lock_file.exists()
    assert (wiki_root / "handoffs" / ".gitkeep").is_file()


# ---------------------------------------------------------------------------
# AC-10: Lossless cross-day idempotent migrate --apply, doctor/orient skew, v2/v99, ADR-024
# ---------------------------------------------------------------------------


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
    flat_handoff.write_text("---\ntype: handoff\nsession_type: feature\nprevious_ref: none\nlast_updated: 2026-11-01\n---\n\n# Handoff\n", encoding="utf-8")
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
    assert s_meta["schema_version"] == 3
    assert s_meta["index_layout"] == "hierarchical"
    assert s_meta["handoff_layout"] == "scoped"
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
    assert flat_handoff.is_file()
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
    assert s_meta["schema_version"] == 3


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
        ("handoff-write", "--session-type", "feature", "--summary-file", str(raw_in), "--completed-work", "a", "--pending-work", "b", "--boot-instruction-file", str(raw_in), "--wiki-deviation-justification-file", str(raw_in)),
        ("handoff-purge", "--apply"),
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


def test_f18_handoff_yaml_scalar_quoting_prevents_injection_and_coercion(tmp_path: Path) -> None:
    """F-18: write_handoff() quotes YAML scalars so ':', '007', and newlines cannot inject or coerce."""
    proj = tmp_path / "yaml_proj"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"

    for dangerous in ("agent: 1", "007", "worker\nx_pwned: true"):
        rel = write_handoff(
            session_type="feature",
            previous_handoff_ref="none",
            summary="YAML scalar test",
            completed_work=["Checked quoting"],
            pending_work=["None"],
            boot_instruction="Verify",
            wiki_deviation_justification="Test",
            agent_id=dangerous,
            wiki_root=wiki_root,
        )
        fm, _ = parse_frontmatter((wiki_root / rel).read_text(encoding="utf-8"))
        assert fm["agent_id"] == dangerous
        assert isinstance(fm["agent_id"], str)
        assert "x_pwned" not in fm


def test_f19_resolve_scoped_prefix_and_reject_traversal(tmp_path: Path) -> None:
    """F-19: _resolve_handoff_path() resolves <scope>/<stem_prefix> and rejects '..' traversal."""
    proj = tmp_path / "prefix_proj"
    proj.mkdir()
    init_project(proj, profile="software", auto_git_init=False)
    wiki_root = proj / ".brain-79"

    rel = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Scoped prefix test",
        completed_work=["Done"],
        pending_work=["Next"],
        boot_instruction="Resume",
        wiki_deviation_justification="Test",
        agent_id="agent_a",
        wiki_root=wiki_root,
    )
    # Strip -<rand4>.md to test scoped prefix resolution
    scoped_prefix = rel.removeprefix("handoffs/").rsplit("-", 1)[0]
    resolved = _resolve_handoff_path(scoped_prefix, wiki_root=wiki_root)
    assert resolved == (wiki_root / rel).resolve()

    with pytest.raises(FileNotFoundError):
        _resolve_handoff_path("agent_a/../../etc/passwd", wiki_root=wiki_root)


def test_f20_custom_wiki_code_digest_parity_and_exact_agent_id_precedence(tmp_path: Path) -> None:
    """F-20: compute_code_digest uses wiki_root and exact agent_id beats unattributed scope-dir match."""
    proj = tmp_path / "custom_proj"
    proj.mkdir()
    (proj / "src").mkdir()
    (proj / "src" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    custom_wiki = proj / "custom_wiki"
    custom_wiki.mkdir()
    (custom_wiki / "SCHEMA.md").write_text(
        "---\nprofile: software\nschema_version: 3\nenforcement: strict\n---\n\n# Schema\n",
        encoding="utf-8",
    )
    (custom_wiki / "INDEX.md").write_text("---\ntype: navigation\nlast_updated: 2026-12-01\n---\n\n# Index\n", encoding="utf-8")
    clear_schema_cache()

    rel = write_handoff(
        session_type="feature",
        previous_handoff_ref="none",
        summary="Custom wiki parity",
        completed_work=["Checked"],
        pending_work=["Next"],
        boot_instruction="Go",
        wiki_deviation_justification="Test",
        agent_id="main",
        wiki_root=custom_wiki,
    )
    # Create an unattributed newer handoff in handoffs/main/ (no agent_id key)
    unattributed = custom_wiki / "handoffs" / "main" / "handoff-2099-01-01-000000-000-ffff.md"
    unattributed.write_text(
        "---\ntype: handoff\nsession_type: feature\nprevious_ref: none\ncreated_at: 2099-01-01T00:00:00Z\nlast_updated: 2099-01-01\n---\n\n# Unattributed\n",
        encoding="utf-8",
    )
    # Exact agent_id="main" must resolve to rel, not unattributed
    assert _resolve_handoff_path("latest", wiki_root=custom_wiki, agent_id="main") == (custom_wiki / rel).resolve()
    # And custom_wiki write_handoff code_digest must match compute_handoff_freshness
    past = datetime.now(UTC).timestamp() - 10.0
    os.utime(custom_wiki / "SCHEMA.md", (past, past))
    os.utime(custom_wiki / "INDEX.md", (past, past))
    assert compute_handoff_freshness(custom_wiki / rel, wiki_root=custom_wiki).state == "fresh"
