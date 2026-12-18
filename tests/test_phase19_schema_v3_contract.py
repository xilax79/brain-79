"""Stage 1 contract tests for SPEC-019: Schema v3, forward-compat guard, x_* & nested YAML, and index_max_lines."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from brain79.core.curate import prepare_curation_guide
from brain79.core.frontmatter import (
    CURRENT_HANDOFF_SCHEMA_VERSION,
    CURRENT_SCHEMA_VERSION,
    MIN_SUPPORTED_SCHEMA_VERSION,
    SchemaConfigError,
    ValidationError,
    clear_schema_cache,
    dump_frontmatter,
    load_active_schema,
    parse_frontmatter,
    validate_frontmatter,
)
from brain79.core.init_project import init_project
from conftest import strip_seeded_foundational_articles
from brain79.core.validation import DEFAULT_INDEX_MAX_LINES, get_index_max_lines


def _run_cli(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        [sys.executable, "-m", "brain79", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        env=merged_env,
    )


def _write_schema(wiki_root: Path, frontmatter_yaml: str) -> None:
    (wiki_root / "SCHEMA.md").write_text(
        f"---\n{frontmatter_yaml.strip()}\n---\n\n# Wiki schema\n",
        encoding="utf-8",
    )
    clear_schema_cache()


def test_schema_config_validation_raises_and_propagates(tmp_path: Path) -> None:
    assert CURRENT_SCHEMA_VERSION == 4  # SPEC-202612 S2/C-4: v4 current, v3 legacy dual-read
    assert MIN_SUPPORTED_SCHEMA_VERSION == 1
    assert CURRENT_HANDOFF_SCHEMA_VERSION == 2
    assert issubclass(SchemaConfigError, ValidationError)

    init_project(tmp_path, auto_git_init=False)
    wiki_root = tmp_path / ".brain-79"

    # Missing or frontmatter-less SCHEMA.md falls back to legacy schema_version: 1
    (wiki_root / "SCHEMA.md").write_text("# No frontmatter\n", encoding="utf-8")
    clear_schema_cache()
    legacy_schema = load_active_schema(wiki_root)
    assert legacy_schema.schema_version == 1
    assert legacy_schema.index_layout == "flat"
    assert legacy_schema.handoff_layout == "flat"
    assert legacy_schema.unknown_key_policy == "strict"

    invalid_configs = [
        "type: schema\nprofile: software\nschema_version: 0\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nschema_version: true\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nschema_version: '3'\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nindex_layout: invalid\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nunknown_key_policy: ignore\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nhandoff_layout: nested\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nindex_max_lines: 49\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nindex_max_lines: 501\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nindex_max_lines: true\nlast_updated: 2026-12-01",
        "type: schema\nprofile: software\nmerge_queue:\n  - bad\nlast_updated: 2026-12-01",
    ]
    for cfg in invalid_configs:
        _write_schema(wiki_root, cfg)
        with pytest.raises(SchemaConfigError):
            load_active_schema(wiki_root)

    # Callers must not swallow SchemaConfigError: CLI exits 1
    _write_schema(wiki_root, "type: schema\nprofile: software\nindex_layout: invalid\nlast_updated: 2026-12-01")
    for cmd in (["lint", "--strict"], ["orient"], ["doctor"], ["stats"], ["ci-check"]):
        res = _run_cli(tmp_path, *cmd)
        assert res.returncode == 1, f"{cmd} unexpectedly succeeded or returned {res.returncode}: {res.stdout} {res.stderr}"

    # F-3: UTF-8 BOM in SCHEMA.md must still trigger SchemaConfigError
    (wiki_root / "SCHEMA.md").write_text(
        "\ufeff---\ntype: schema\nprofile: software\nindex_layout: invalid\nlast_updated: 2026-12-01\n---\n",
        encoding="utf-8",
    )
    clear_schema_cache()
    with pytest.raises(SchemaConfigError):
        load_active_schema(wiki_root)

    # F-5: check_anti_sprawl_overlap and check_file_health must not swallow SchemaConfigError
    from brain79.core.validation import check_anti_sprawl_overlap
    from brain79.core.wiki import check_file_health

    with pytest.raises(SchemaConfigError):
        check_anti_sprawl_overlap(
            {"type": "feature", "applies_to": ["features/other.md"]},
            "features/new.md",
            wiki_root=wiki_root,
        )
    with pytest.raises(SchemaConfigError):
        check_file_health(
            wiki_root,
            "decisions/a.md",
            "---\ntype: decision\nsummary: s\nstatus: accepted\ndate: 2026-12-01\ndeciders: [x]\nlast_updated: 2026-12-01\n---\n\n# A\n",
        )


def test_x_ext_and_nested_yaml_roundtrip(tmp_path: Path) -> None:
    init_project(tmp_path, auto_git_init=False)
    wiki_root = tmp_path / ".brain-79"
    _write_schema(
        wiki_root,
        "type: schema\nprofile: software\nschema_version: 3\n"
        "merge_queue:\n  mode: squash\n  max_retries: 2\nlast_updated: 2026-12-01",
    )
    schema = load_active_schema(wiki_root)
    assert schema.merge_queue == {"mode": "squash", "max_retries": 2}

    meta = {
        "type": "feature",
        "status": "shipped",
        "version": "0.20.0",
        "summary": "nested x_* extension test",
        "applies_to": ["src/brain79/core/frontmatter.py"],
        "last_updated": "2026-12-01",
        "x_meta": {"owner": "payments", "tier": 1, "tags": ["a", "b"]},
        "x_flag": True,
    }
    validate_frontmatter(meta, "features/nested.md", schema=schema)
    dumped = dump_frontmatter(meta, "## Overview\n\nBody.\n")
    parsed_meta, parsed_body = parse_frontmatter(dumped)
    assert parsed_meta["x_meta"] == {"owner": "payments", "tier": 1, "tags": ["a", "b"]}
    assert parsed_meta["x_flag"] is True
    assert "## Overview" in parsed_body

    # F-6: YAML-ambiguous scalars, None, multiline strings, and scalar lists round-trip losslessly
    edge_meta = {
        "type": "navigation",
        "shard": "0",
        "last_updated": "2026-12-01",
        "x_items": ["a: b", "true", "0"],
        "x_note": "line1\nline2",
        "x_null": None,
    }
    edge_parsed, _ = parse_frontmatter(dump_frontmatter(edge_meta, ""))
    assert edge_parsed["shard"] == "0" and isinstance(edge_parsed["shard"], str)
    assert edge_parsed["x_items"] == ["a: b", "true", "0"]
    assert edge_parsed["x_note"] == "line1\nline2"
    assert edge_parsed["x_null"] is None


def test_navigation_and_handoff_optional_keys(tmp_path: Path) -> None:
    init_project(tmp_path, auto_git_init=False)
    wiki_root = tmp_path / ".brain-79"
    schema = load_active_schema(wiki_root)

    nav_meta = {
        "type": "navigation",
        "index_kind": "shard",
        "section": "features",
        "shard": "a",
        "last_updated": "2026-12-01",
        "x_custom_nav": "ok",
    }
    validate_frontmatter(nav_meta, "features/INDEX-a.md", schema=schema)

    handoff_meta = {
        "type": "handoff",
        "session_type": "feature",
        "previous_ref": "none",
        "last_updated": "2026-12-01",
        "agent_id": "agent_a",
        "worktree_id": "wt-0123456789ab",
        "session_id": "sess-1",
        "x_trace_id": 42,
    }
    validate_frontmatter(handoff_meta, "handoffs/agent_a/handoff-1.md", schema=schema)


def test_unknown_key_policy_warn_and_advisories(tmp_path: Path) -> None:
    init_project(tmp_path, auto_git_init=False)
    wiki_root = tmp_path / ".brain-79"
    # Restore the empty-wiki precondition this advisory test was written against
    # (seeded section indexes are orphans under the v2 flat layout exercised below).
    strip_seeded_foundational_articles(wiki_root)

    # Strict rejects unknown key
    strict_schema = load_active_schema(wiki_root)
    art_meta = {
        "type": "topic",
        "summary": "unknown key test",
        "last_updated": "2026-12-01",
        "mystery_field": "hello",
    }
    with pytest.raises(ValidationError):
        validate_frontmatter(art_meta, "topics/unknown.md", schema=strict_schema)

    # Warn allows write and collects advisories
    _write_schema(
        wiki_root,
        "type: schema\nprofile: software\nschema_version: 2\nunknown_key_policy: warn\nlast_updated: 2026-12-01",
    )
    warn_schema = load_active_schema(wiki_root)
    advisories: list[dict[str, str]] = []
    validate_frontmatter(art_meta, "topics/unknown.md", schema=warn_schema, advisories=advisories)
    assert any(a["rule"] == "frontmatter_unknown_key" for a in advisories)

    # Write article and verify lint --strict exits 0 with info advisory
    (wiki_root / "topics").mkdir(exist_ok=True)
    (wiki_root / "topics" / "unknown.md").write_text(
        dump_frontmatter(art_meta, "# Topic\n\n## Overview\n\nDetails.\n\n[← Back to Index](../INDEX.md)\n"),
        encoding="utf-8",
    )
    _run_cli(tmp_path, "navigate", "--regenerate")
    lint_res = _run_cli(tmp_path, "lint", "--strict", "--format", "json")
    assert lint_res.returncode == 0, lint_res.stdout + lint_res.stderr
    lint_data = json.loads(lint_res.stdout)
    issues = lint_data.get("issues", [])
    unknown_issues = [i for i in issues if i.get("rule") == "frontmatter_unknown_key"]
    assert unknown_issues
    assert all(i.get("severity") == "info" for i in unknown_issues)


def test_forward_compat_readonly_and_12_mutators_fail_closed(tmp_path: Path) -> None:
    init_project(tmp_path, auto_git_init=False)
    wiki_root = tmp_path / ".brain-79"

    # Write a valid topic with a non-x_* future unknown key, then remove AGENTS.md
    (wiki_root / "topics").mkdir(exist_ok=True)
    art_meta = {
        "type": "topic",
        "summary": "future schema article",
        "last_updated": "2026-12-01",
        "future_field": "v99_data",
    }
    (wiki_root / "topics" / "future.md").write_text(
        dump_frontmatter(art_meta, "# Future\n\n## Overview\n\nContent.\n\n[← Back to Index](../INDEX.md)\n"),
        encoding="utf-8",
    )
    _run_cli(tmp_path, "navigate", "--regenerate")
    # SPEC-202612 S1/C-3: handoff-write CLI is gone; seed via core module (S4).
    # S2: fresh wikis are v4 (no handoffs location); seed on a v3 downgrade.
    _schema_meta, _schema_body = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    _schema_meta["schema_version"] = 3
    _schema_meta["handoff_layout"] = "scoped"
    (wiki_root / "SCHEMA.md").write_text(
        dump_frontmatter(_schema_meta, _schema_body), encoding="utf-8", newline="\n"
    )
    clear_schema_cache()
    # Seed a legacy handoff file directly (SPEC-202612 S4: handoff module deleted).
    _handoffs_dir = wiki_root / "handoffs"
    _handoffs_dir.mkdir(parents=True, exist_ok=True)
    (_handoffs_dir / "handoff-seed.md").write_text(
        "---\ntype: handoff\nsummary: initial handoff\nsession_type: work\nprevious_ref: none\nlast_updated: 2026-12-01\n---\n\n# initial handoff\n",
        encoding="utf-8",
    )

    # Upgrade SCHEMA.md to schema_version: 99
    _write_schema(
        wiki_root,
        "type: schema\nprofile: software\nschema_version: 99\nlast_updated: 2026-12-01",
    )

    # Read-only commands succeed (exit 0)
    readonly_cmds = [
        ["orient"],
        ["context", "future"],
        ["search", "future"],
        ["read", "topics/future.md"],
        ["read-batch", "--paths", "topics/future.md"],
        ["stats", "--format", "json"],
        ["lint", "--strict", "--format", "json"],
        ["ci-check", "--format", "json"],
        ["doctor", "--format", "json"],
        ["index"],
        ["list"],
        ["schema"],
    ]
    for cmd in readonly_cmds:
        res = _run_cli(tmp_path, *cmd)
        assert res.returncode == 0, f"Read-only {cmd} failed ({res.returncode}): {res.stdout}\n{res.stderr}"

    # doctor reports status="info"
    doctor_data = json.loads(_run_cli(tmp_path, "doctor", "--format", "json").stdout)
    assert any(c.get("status") == "info" and "99" in c.get("message", "") for c in doctor_data.get("checks", []))

    # orient emits forward-skew notice even without AGENTS.md
    agents_md = tmp_path / "AGENTS.md"
    if agents_md.exists():
        agents_md.unlink()
    orient_res = _run_cli(tmp_path, "orient")
    assert orient_res.returncode == 0
    assert "99" in orient_res.stdout or "newer" in orient_res.stdout.lower()

    # JSON outputs are valid JSON and surface forward-skew notice (F-2)
    stats_data = json.loads(_run_cli(tmp_path, "stats", "--format", "json").stdout)
    assert isinstance(stats_data, dict)
    assert "99" in stats_data.get("wiki", {}).get("schema_forward_skew", "")
    lint_data = json.loads(_run_cli(tmp_path, "lint", "--strict", "--format", "json").stdout)
    unknown_issues = [i for i in lint_data.get("issues", []) if i.get("rule") == "frontmatter_unknown_key"]
    assert unknown_issues and all(i.get("severity") == "info" for i in unknown_issues)
    skew_issues = [i for i in lint_data.get("issues", []) if i.get("rule") == "schema_forward_skew"]
    assert skew_issues and all(i.get("severity") == "info" and "99" in i.get("message", "") for i in skew_issues)
    ci_data = json.loads(_run_cli(tmp_path, "ci-check", "--format", "json").stdout)
    assert isinstance(ci_data, dict)
    assert "99" in ci_data.get("schema_forward_skew", "")

    # All 12 mutators fail closed (exit 1)
    payload_file = tmp_path / "payload.json"
    payload_file.write_text('{"writes": []}', encoding="utf-8")
    writes_file = tmp_path / "writes.json"
    writes_file.write_text("[]", encoding="utf-8")
    content_file = tmp_path / "article.md"
    content_file.write_text(
        "---\ntype: topic\nsummary: x\nlast_updated: 2026-12-01\n---\n\n# X\n",
        encoding="utf-8",
    )
    summary_file = tmp_path / "summary.txt"
    summary_file.write_text("session summary", encoding="utf-8")

    mutators = [
        ["session-commit", "--file", str(payload_file)],
        ["edit", "topics/future.md", "--old-text", "Content.", "--new-text", "New."],
        ["write", "topics/new.md", "--content-file", str(content_file)],
        ["write-many", "--file", str(writes_file)],
        # SPEC-202612 S1/C-3: handoff-write/handoff-purge are unknown (exit 2).
        ["ingest", "--session-summary-file", str(summary_file)],
        ["navigate", "--regenerate"],
        ["migrate", "--apply"],
        ["update-project"],
        ["doctor", "--fix"],
        ["init", "--upgrade"],
    ]
    for cmd in mutators:
        res = _run_cli(tmp_path, *cmd)
        assert res.returncode == 1, f"Mutator {cmd} did not fail closed with exit 1 (got {res.returncode}): {res.stdout}\n{res.stderr}"

    # F-1: MCP mutators and run_doctor(fix=True) also fail closed on schema_version: 99
    from brain79 import config, server
    from brain79.core.doctor import run_doctor

    prev_proj = config._project_root
    try:
        config.set_project_root(tmp_path)
        edit_res = server.brain79_edit("topics/future.md", [{"old_text": "Content.", "new_text": "New."}])
        assert edit_res.startswith("Error:") and "schema_version=99" in edit_res
        commit_res = server.brain79_session_commit(
            writes=[
                {
                    "path": "topics/b.md",
                    "content": "---\ntype: topic\nsummary: b\nlast_updated: 2026-12-01\n---\n\n# B\n\n## Overview\n\nB\n",
                }
            ]
        )
        assert "Commit Validation Failed:" in commit_res and "schema_version=99" in commit_res
        assert not (wiki_root / "topics" / "b.md").exists()
    finally:
        config._project_root = prev_proj

    with pytest.raises(SchemaConfigError):
        run_doctor(project_root=tmp_path, wiki_root=wiki_root, fix=True)
    assert "Content." in (wiki_root / "topics" / "future.md").read_text(encoding="utf-8")


def test_get_index_max_lines_precedence_and_curate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    init_project(tmp_path, auto_git_init=False)
    wiki_root = tmp_path / ".brain-79"
    monkeypatch.delenv("BRAIN79_INDEX_MAX_LINES", raising=False)

    assert get_index_max_lines(wiki_root) == DEFAULT_INDEX_MAX_LINES

    _write_schema(
        wiki_root,
        "type: schema\nprofile: software\nschema_version: 3\nindex_max_lines: 60\nlast_updated: 2026-12-01",
    )
    assert get_index_max_lines(wiki_root) == 60

    guide = prepare_curation_guide(wiki_root)
    assert "/ 60 max lines" in guide

    monkeypatch.setenv("BRAIN79_INDEX_MAX_LINES", "250")
    assert get_index_max_lines(wiki_root) == 250

    monkeypatch.setenv("BRAIN79_INDEX_MAX_LINES", "999")
    assert get_index_max_lines(wiki_root) == 60

    # F-4: check_index_size and validate_article_content honor non-CWD wiki_root index_max_lines
    from brain79.core.lint_organizational import check_index_size
    from brain79.core.validation import validate_article_content

    monkeypatch.delenv("BRAIN79_INDEX_MAX_LINES", raising=False)
    oversized_index = "---\ntype: navigation\nlast_updated: 2026-12-01\n---\n\n# Project index\n\n## Quick navigation\n\n" + "\n".join(
        f"- [Doc {i}](topics/doc-{i}.md)" for i in range(68)
    ) + "\n"
    (wiki_root / "INDEX.md").write_text(oversized_index, encoding="utf-8")
    size_issues = check_index_size(wiki_root)
    assert size_issues and size_issues[0].rule == "index_size_limit"
    with pytest.raises(ValidationError) as exc_info:
        validate_article_content("INDEX.md", oversized_index, wiki_root=wiki_root)
    assert exc_info.value.rule == "index_oversized"
