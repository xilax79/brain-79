"""SPEC-021 Stage 1 tests: product umbrella governance (AC-1..AC-4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
import json
import os
import re
import subprocess
from typing import Any
from unittest.mock import patch

import pytest

from brain79.config import project_context, set_project_root
from brain79.core.drift import (
    CONFLICT_SENTINEL_DIGEST,
    DRIFT_LOCK_FILENAME,
    WorkspaceIndex,
    check_article_drift,
    load_drift_lock,
    save_drift_lock,
)
from brain79.core.drift import EMPTY_SECTION_WILDCARD_DIGEST
from brain79.core.frontmatter import (
    RETIRED_STATUSES,
    SOFTWARE_PROFILE_SCHEMA,
    SchemaConfigError,
    ValidationError,
    clear_schema_cache,
    generate_frontmatter_template,
    load_active_schema,
    validate_frontmatter,
)
from brain79.core.lint_organizational import (
    check_applies_to_target_missing,
    check_missing_foundational_articles,
    lint_organizational,
)
from brain79.core.migration import migrate_wiki
from brain79.core.orient import orient
from brain79.core.session_commit import commit_session
from brain79.core.validation import is_intra_wiki_section_wildcard
from brain79.core.wiki import write_article, write_many_articles

from brain79.core.drift_merge import merge_drift_lock_files

_TODAY = datetime.now(UTC).strftime("%Y-%m-%d")
_SENTINEL = {"digest": EMPTY_SECTION_WILDCARD_DIGEST, "count": 0, "targets": {}}


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=True)
    return res.stdout.strip()


def _commit_all(p_root: Path, msg: str = "initial") -> None:
    _git(p_root, "add", "-A")
    _git(p_root, "commit", "-m", msg)


def _init_project(
    base: Path,
    *,
    wiki_name: str = ".brain-79",
    profile: str = "software",
    enforcement: str = "strict",
    extra_schema: str = "",
    sub: str = "proj",
) -> tuple[Path, Path]:
    p_root = base / sub
    w_root = p_root / wiki_name
    for d in ("features", "product", "architecture", "decisions", "topics", "changelog", "handoffs"):
        (w_root / d).mkdir(parents=True, exist_ok=True)
    (p_root / "src").mkdir(parents=True, exist_ok=True)
    (w_root / "INDEX.md").write_text(
        "---\ntype: navigation\nlast_updated: 2026-11-27\n---\n\n# Project index\n\n## Quick navigation\n",
        encoding="utf-8", newline="\n",
    )
    (w_root / "SCHEMA.md").write_text(
        f"---\nprofile: {profile}\nenforcement: {enforcement}\nschema_version: 3\n"
        f"index_layout: hierarchical\nhandoff_layout: scoped\nunknown_key_policy: strict\n"
        f"foundational_anchor_severity: info\ncoverage_exclude: []\n{extra_schema}---\n\n# Schema\n",
        encoding="utf-8", newline="\n",
    )
    (p_root / "src" / "auth.py").write_text(
        "def login(user: str) -> bool:\n    return bool(user)\n", encoding="utf-8", newline="\n"
    )
    (p_root / "src" / "app.py").write_text(
        "def run_app() -> bool:\n    return True\n", encoding="utf-8", newline="\n"
    )
    (p_root / "README.md").write_text("# Test project\n", encoding="utf-8", newline="\n")
    (p_root / "AGENTS.md").write_text("# Agents\n", encoding="utf-8", newline="\n")
    _git(p_root, "init")
    _git(p_root, "config", "user.email", "test@example.com")
    _git(p_root, "config", "user.name", "Test User")
    _commit_all(p_root)
    clear_schema_cache()
    return p_root, w_root


def _applies_block(patterns: list[str] | None) -> str:
    if not patterns:
        return ""
    return "applies_to:\n" + "".join(f'  - "{p}"\n' for p in patterns)


def _product_md(patterns: list[str] | None, *, body_extra: str = "", status: str | None = None, last_updated: str | None = None) -> str:
    st = f"status: {status}\n" if status else ""
    return (
        "---\ntype: product\nsummary: product capability umbrella for tests\n"
        f"{st}last_updated: {last_updated or _TODAY}\n{_applies_block(patterns)}---\n\n"
        f"# Product overview\n\n## Overview\n\nProduct vision and domain scope.{body_extra}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _feature_md(title: str, patterns: list[str] | None, *, status: str = "shipped", body_extra: str = "", last_updated: str | None = None) -> str:
    return (
        "---\ntype: feature\nsummary: feature summary for testing\n"
        f"status: {status}\nversion: 0.1.0\nlast_updated: {last_updated or _TODAY}\n{_applies_block(patterns)}---\n\n"
        f"# Feature — {title}\n\n## Overview\n\nDescribes {title}.{body_extra}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _arch_md(patterns: list[str] | None, *, body_extra: str = "") -> str:
    return (
        "---\ntype: architecture\nsummary: architecture overview for tests\nstability: stable\n"
        f"last_updated: {_TODAY}\n{_applies_block(patterns)}---\n\n"
        "# Architecture overview\n\n## Overview\n\nSystem structure.{body_extra}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _decision_md(*, status: str = "accepted") -> str:
    return (
        "---\ntype: decision\nsummary: decision summary for testing\n"
        f"status: {status}\ndate: {_TODAY}\ndeciders: [tester]\nlast_updated: {_TODAY}\n---\n\n"
        "# Decision — Sample\n\n## Status\n\nAccepted.\n\n## Context\n\nContext.\n\n"
        "## Decision\n\nDecision.\n\n## Consequences\n\nConsequences.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _disk_article(w_root: Path, rel: str, content: str) -> None:
    path = w_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def _rule_text(exc: BaseException) -> str:
    parts = [str(getattr(exc, "rule", "")), str(exc)]
    issues = getattr(exc, "issues", None)
    if isinstance(issues, list):
        parts.extend(str(i.get("rule", "")) + " " + str(i.get("message", "")) for i in issues if isinstance(i, dict))
    return "\n".join(parts)


def _lock_entry(w_root: Path, rel: str) -> dict | None:
    locked = load_drift_lock(w_root)
    if locked is None:
        return None
    entry = locked["articles"].get(rel)
    if not isinstance(entry, dict):
        return None
    result: dict[str, Any] = {str(k): v for k, v in entry.items()}
    return result


# ---------------------------------------------------------------------------
# AC-1
# ---------------------------------------------------------------------------


def test_ac1_bootstrap_single_product_block_software(tmp_path: Path) -> None:
    from brain79.core.auto_map import analyze_repository_boundaries
    from brain79.core.bootstrap import run_bootstrap
    from brain79.core.init_project import init_project

    p_root = tmp_path / "software"
    p_root.mkdir()
    (p_root / "README.md").write_text("# Demo project\n\nA demo application.\n", encoding="utf-8")
    (p_root / "src" / "engine").mkdir(parents=True)
    (p_root / "src" / "engine" / "frogger.js").write_text("export const hop = 1;\n", encoding="utf-8")
    set_project_root(p_root)
    clear_schema_cache()
    try:
        init_project(p_root, profile="software")
        combined = run_bootstrap()
    finally:
        set_project_root(None)
        clear_schema_cache()

    assert combined.count("type: product") == 1
    start = combined.index("Example for `product/overview.md`")
    end = combined.index("Example for `architecture/overview.md`")
    block = combined[start:end]
    assert '- ".brain-79/features/*.md"' in block
    assert "bootstrap: true" in block
    assert "generated_by: brain79_bootstrap" in block
    m_summary = re.search(r"^   summary:\s*(.+)$", block, flags=re.MULTILINE)
    assert m_summary is not None
    assert not m_summary.group(1).strip().istitle()
    assert 'governs `".brain-79/features/*.md"`' in combined or '".brain-79/features/*.md"' in combined
    if "### Ready-to-paste frontmatter blocks" in combined:
        tail = combined.split("### Ready-to-paste frontmatter blocks", 1)[1]
        assert "product/overview.md" not in tail
        assert "type: product" not in tail
    report = analyze_repository_boundaries(p_root)
    seen: set[str] = set()
    for prop in report.proposals:
        assert prop.article_path.startswith(("architecture/", "features/"))
        pats = set(prop.applies_to)
        assert seen.isdisjoint(pats)
        seen |= pats

    # Zero detectable modules: canonical block still present.
    p2 = tmp_path / "zero"
    p2.mkdir()
    (p2 / "README.md").write_text("# Empty project\n", encoding="utf-8")
    set_project_root(p2)
    try:
        init_project(p2, profile="software")
        combined2 = run_bootstrap()
    finally:
        set_project_root(None)
        clear_schema_cache()
    assert combined2.count("type: product") == 1
    assert "*No source code modules detected.*" in combined2


def test_ac1_general_profile_no_product_block(tmp_path: Path) -> None:
    from brain79.core.bootstrap import run_bootstrap
    from brain79.core.init_project import init_project

    p_root = tmp_path / "general"
    p_root.mkdir()
    (p_root / "src").mkdir()
    (p_root / "src" / "notes.py").write_text("x = 1\n", encoding="utf-8")
    set_project_root(p_root)
    clear_schema_cache()
    try:
        init_project(p_root, profile="general")
        combined = run_bootstrap(auto_map=True)
    finally:
        set_project_root(None)
        clear_schema_cache()
    assert "type: product" not in combined
    assert "product/overview.md" not in combined.split("## Bootstrap Instructions", 1)[-1].split("**Required articles:**")[-1]
    assert ".brain-79/features/*.md" not in combined


def test_ac1_schema_product_template_and_status(tmp_path: Path) -> None:
    _p, w_root = _init_project(tmp_path)
    schema = load_active_schema(w_root)
    tpl = generate_frontmatter_template("product", schema=schema)
    assert ".brain-79/features/*.md" in tpl
    tpl_custom = generate_frontmatter_template("product", schema=schema, wiki_rel="custom_wiki")
    assert "custom_wiki/features/*.md" in tpl_custom
    assert ".brain-79/features" not in tpl_custom
    # Dynamic resolution (R-1.3.3): omitted wiki_rel resolves from the active
    # workspace context, here a custom_wiki root bound via project_context.
    p_dyn, w_dyn = _init_project(tmp_path, wiki_name="custom_wiki", sub="dyn_proj")
    with project_context(p_dyn, w_dyn):
        dyn_schema = load_active_schema(w_dyn)
        tpl_dyn = generate_frontmatter_template("product", schema=dyn_schema)
    assert "custom_wiki/features/*.md" in tpl_dyn
    assert ".brain-79/features" not in tpl_dyn

    _p2, w_general = _init_project(tmp_path, profile="general", sub="general_proj")
    general_schema = load_active_schema(w_general)
    tpl_general = generate_frontmatter_template("product", schema=general_schema)
    assert "applies_to" not in tpl_general

    assert "status" in SOFTWARE_PROFILE_SCHEMA["product"]["optional"]
    assert SOFTWARE_PROFILE_SCHEMA["product"]["enum"]["status"] == [
        "draft", "active", "archived", "deprecated", "superseded", "legacy",
    ]
    assert SOFTWARE_PROFILE_SCHEMA["product"]["required"] == ["type", "summary", "last_updated"]
    assert RETIRED_STATUSES == frozenset({"superseded", "deprecated", "rejected", "archived"})

    base_meta = {"type": "product", "summary": "domain summary", "last_updated": _TODAY}
    validate_frontmatter(base_meta, "product/overview.md", schema=schema)
    for st in ("draft", "active", "archived", "deprecated", "superseded", "legacy"):
        validate_frontmatter({**base_meta, "status": st}, "product/overview.md", schema=schema)
    with pytest.raises(ValidationError):
        validate_frontmatter({**base_meta, "status": "bogus"}, "product/overview.md", schema=schema)

    import brain79
    template_text = (Path(brain79.__file__).parent / "templates" / "SCHEMA.md").read_text(encoding="utf-8")
    product_section = template_text.split("# Product (product/*.md)", 1)[1].split("# Topic", 1)[0]
    assert ".brain-79/features/*.md" in product_section


# ---------------------------------------------------------------------------
# AC-2
# ---------------------------------------------------------------------------


def test_ac2_day0_empty_wildcard_writes(tmp_path: Path) -> None:
    for wiki_name in (".brain-79", "custom_wiki"):
        p_root, w_root = _init_project(tmp_path, wiki_name=wiki_name, sub=f"proj_{wiki_name.strip('.')}")
        wiki_rel = wiki_name
        write_article("product/overview.md", _product_md([f"{wiki_rel}/features/*.md"]), wiki_root=w_root)
        assert _lock_entry(w_root, "product/overview.md") == _SENTINEL
        wa = "README.md" if wiki_name == ".brain-79" else None
        _ = wa
        write_article(
            "architecture/overview.md",
            _arch_md([f"{wiki_rel}/features/*.md", "src/auth.py"]),
            wiki_root=w_root,
        )
        entry = _lock_entry(w_root, "architecture/overview.md")
        assert entry is not None and entry["count"] == 1 and "src/auth.py" in entry["targets"]
        issues = [i for i in check_applies_to_target_missing(w_root) if i.rule == "applies_to_target_missing"]
        assert issues == []

        # ./-prefixed and bare variants get the sentinel too.
        write_article("product/prefixed.md", _product_md([f"./{wiki_rel}/features/*.md"]), wiki_root=w_root)
        assert _lock_entry(w_root, "product/prefixed.md") == _SENTINEL
        write_article("product/bare.md", _product_md(["features/*.md"]), wiki_root=w_root)
        assert _lock_entry(w_root, "product/bare.md") == _SENTINEL
        # Mixed list with an existing file: no target-missing, lock counts README.
        write_article(
            "product/mixed.md",
            _product_md([f"{wiki_rel}/features/*.md", "README.md"]),
            wiki_root=w_root,
        )
        mixed = _lock_entry(w_root, "product/mixed.md")
        assert mixed is not None and mixed["count"] == 1 and "README.md" in mixed["targets"]
        # force_validation_skip: written but no lock entry.
        write_article(
            "product/forced.md",
            _product_md([f"{wiki_rel}/features/*.md"]),
            force_validation_skip=True,
            wiki_root=w_root,
        )
        assert _lock_entry(w_root, "product/forced.md") is None

    # write_many + balanced commit_session variants.
    _p, w_root = _init_project(tmp_path, sub="many_proj")
    write_many_articles(
        [
            {"path": "product/overview.md", "content": _product_md([".brain-79/features/*.md"])},
            {"path": "architecture/overview.md", "content": _arch_md([".brain-79/features/*.md"])},
        ],
        wiki_root=w_root,
    )
    assert _lock_entry(w_root, "product/overview.md") == _SENTINEL
    assert _lock_entry(w_root, "architecture/overview.md") == _SENTINEL

    _p2, w_bal = _init_project(tmp_path, enforcement="balanced", sub="balanced_proj")
    receipt = commit_session(
        writes=[{"path": "product/overview.md", "content": _product_md([".brain-79/features/*.md"])}],
        wiki_root=w_bal,
    )
    assert receipt["success"] is True
    assert not any("applies_to_target_missing" in w for w in receipt["warnings"])
    assert _lock_entry(w_bal, "product/overview.md") == _SENTINEL


def test_ac2_root_wide_and_typo_patterns_rejected(tmp_path: Path) -> None:
    _p, w_root = _init_project(tmp_path)
    bad_single = [
        ".brain-79/features/auht*.md",
        ".brain-79/features/missing.md",
        "*.md",
        "**/*.md",
        ".brain-79/features/*/*.md",
        "",
        ".",
        "..",
        "../features/*.md",
        "specs/*.md",
        "src/nonexistent/*.py",
    ]
    for pat in bad_single:
        with pytest.raises(ValidationError) as excinfo:
            write_article("product/bad.md", _product_md([pat]), wiki_root=w_root)
        assert "applies_to_target_missing" in _rule_text(excinfo.value), pat
    with pytest.raises(ValidationError) as excinfo:
        write_article(
            "product/bad.md",
            _product_md([".brain-79/features/*.md", "MISSING_README.md"]),
            wiki_root=w_root,
        )
    assert "applies_to_target_missing" in _rule_text(excinfo.value)
    # Root-wide via commit_session (strict): rejected even though *.md matches files.
    with pytest.raises(ValidationError) as excinfo:
        commit_session(
            writes=[{"path": "product/bad.md", "content": _product_md(["*.md"])}],
            wiki_root=w_root,
        )
    assert "applies_to_target_missing" in _rule_text(excinfo.value)
    # Root-wide via lint on a hand-authored file: info issue regardless of matches.
    _disk_article(w_root, "product/rootwide.md", _product_md(["**/*.md"]))
    issues = [
        i for i in check_applies_to_target_missing(w_root, workspace_index=WorkspaceIndex.build(_p, w_root))
        if i.rule == "applies_to_target_missing" and i.path == "product/rootwide.md"
    ]
    assert issues and issues[0].severity == "info"

    # Custom wiki root: the standard .brain-79 prefix must not be accepted.
    _p2, w_custom = _init_project(tmp_path, wiki_name="custom_wiki", sub="custom_bad")
    with pytest.raises(ValidationError) as excinfo:
        write_article("product/bad.md", _product_md([".brain-79/features/*.md"]), wiki_root=w_custom)
    assert "applies_to_target_missing" in _rule_text(excinfo.value)

    # Balanced: root-wide downgrades to a warning instead of raising.
    _p3, w_bal = _init_project(tmp_path, enforcement="balanced", sub="balanced_bad")
    out = write_article("product/bad.md", _product_md(["*.md"]), wiki_root=w_bal)
    assert "applies_to_target_missing" in out


def test_ac2_zero_to_one_ripple_guardb_and_allow_partial(tmp_path: Path) -> None:
    for wiki_name in (".brain-79", "custom_wiki"):
        tag = wiki_name.strip(".") or "std"
        _p, w_root = _init_project(tmp_path, wiki_name=wiki_name, sub=f"ripple_{tag}")
        write_article("product/overview.md", _product_md([f"{wiki_name}/features/*.md"]), wiki_root=w_root)
        feat = _feature_md("Auth", ["src/auth.py"])
        with pytest.raises(ValidationError) as excinfo:
            commit_session(writes=[{"path": "features/auth.md", "content": feat}], wiki_root=w_root)
        assert "unresolved_session_ripple" in _rule_text(excinfo.value)
        assert not (w_root / "features" / "auth.md").exists()
        with pytest.raises(ValidationError) as excinfo:
            commit_session(
                writes=[{"path": "features/auth.md", "content": feat}],
                verified_articles=[{"path": "product/overview.md", "reason": "Attempting umbrella bypass on first feature"}],
                wiki_root=w_root,
            )
        assert "verified_article_umbrella_bypass_forbidden" in _rule_text(excinfo.value)

        # allow_partial_ripple succeeds and keeps the sentinel entry.
        receipt = commit_session(
            writes=[{"path": "features/auth.md", "content": feat}],
            allow_partial_ripple=True,
            wiki_root=w_root,
        )
        assert receipt["success"] is True
        assert _lock_entry(w_root, "product/overview.md") == _SENTINEL

        # Updating the umbrella in the same commit succeeds.
        _p2, w2 = _init_project(tmp_path, wiki_name=wiki_name, sub=f"ripple_ok_{tag}")
        write_article("product/overview.md", _product_md([f"{wiki_name}/features/*.md"]), wiki_root=w2)
        receipt2 = commit_session(
            writes=[
                {"path": "features/auth.md", "content": feat},
                {"path": "product/overview.md", "content": _product_md([f"{wiki_name}/features/*.md"], body_extra=" Updated.")},
            ],
            wiki_root=w2,
        )
        assert receipt2["success"] is True

        # Volatile-only edit on the feature: no drift/ripple on the umbrella.
        receipt3 = commit_session(
            writes=[{"path": "features/auth.md", "content": _feature_md("Auth", ["src/auth.py"], last_updated="2026-12-14")}],
            wiki_root=w2,
        )
        assert receipt3["success"] is True

        # Internal body-only code refactor verified on leaf articles: silent.
        (_p2 / "src" / "auth.py").write_text(
            "def login(user: str) -> bool:\n    return user != ''\n", encoding="utf-8", newline="\n"
        )
        write_article("architecture/overview.md", _arch_md(["src/auth.py"]), wiki_root=w2)
        receipt4 = commit_session(
            verified_articles=[
                {"path": "features/auth.md", "reason": "Internal body refactor with identical public signature"},
                {"path": "architecture/overview.md", "reason": "Internal body refactor with identical public signature"},
            ],
            wiki_root=w2,
        )
        assert receipt4["success"] is True

    # Hand-authored unlocked umbrellas (both prefixed and bare patterns).
    for pat in (".brain-79/features/*.md", "features/*.md"):
        _p3, w3 = _init_project(tmp_path, sub=f"unlocked_{'bare' if pat.startswith('features') else 'prefixed'}")
        _disk_article(w3, "product/overview.md", _product_md([pat]))
        with pytest.raises(ValidationError) as excinfo:
            commit_session(
                writes=[{"path": "features/auth.md", "content": _feature_md("Auth", ["src/auth.py"])}],
                wiki_root=w3,
            )
        assert "unresolved_session_ripple" in _rule_text(excinfo.value), pat
        with pytest.raises(ValidationError) as excinfo:
            commit_session(
                writes=[{"path": "features/auth.md", "content": _feature_md("Auth", ["src/auth.py"])}],
                verified_articles=[{"path": "product/overview.md", "reason": "Attempting umbrella bypass on first feature"}],
                wiki_root=w3,
            )
        assert "verified_article_umbrella_bypass_forbidden" in _rule_text(excinfo.value), pat

    # Verified-only day-0 umbrella (R-1.6.2 fifth lock-staging site): a
    # hand-authored product with zero features verified via verified_articles
    # must stage the empty-section sentinel, so the same-day first feature
    # surfaces added drift / ripple instead of the pre-fix blind spot.
    p4, w4 = _init_project(tmp_path, sub="verified_day0")
    _disk_article(w4, "product/overview.md", _product_md([".brain-79/features/*.md"]))
    _existing_lock = load_drift_lock(w4)
    assert _existing_lock is None or "product/overview.md" not in _existing_lock["articles"]
    r_verified_day0 = commit_session(
        verified_articles=[{"path": "product/overview.md", "reason": "Day-zero umbrella verified with zero governed features yet"}],
        wiki_root=w4,
    )
    assert r_verified_day0["success"] is True
    _after_lock = load_drift_lock(w4)
    assert _after_lock is not None and _after_lock["articles"].get("product/overview.md") == _SENTINEL
    with pytest.raises(ValidationError) as excinfo:
        commit_session(
            writes=[{"path": "features/auth.md", "content": _feature_md("Auth", ["src/auth.py"])}],
            wiki_root=w4,
        )
    assert "unresolved_session_ripple" in _rule_text(excinfo.value)
    write_article("features/auth.md", _feature_md("Auth", ["src/auth.py"]), wiki_root=w4)
    drifts_day0 = check_article_drift(
        "product/overview.md", wiki_root=w4, project_root=p4,
        workspace_index=WorkspaceIndex.build(p4, w4),
    )
    assert [d["drift_kind"] for d in drifts_day0] == ["added"]
    assert drifts_day0[0]["target_file"] == ".brain-79/features/auth.md"


def test_ac2_drift_added_deleted_and_locked_sentinel_merge(tmp_path: Path) -> None:
    # Sentinel 0->1: one added entry per new feature.
    p_root, w_root = _init_project(tmp_path, sub="drift_added")
    write_article("product/overview.md", _product_md([".brain-79/features/*.md"]), wiki_root=w_root)
    write_article("features/auth.md", _feature_md("Auth", ["src/auth.py"]), wiki_root=w_root)
    write_article("features/mfa.md", _feature_md("Mfa", ["README.md"]), wiki_root=w_root)
    drifts = check_article_drift(
        "product/overview.md", wiki_root=w_root, project_root=p_root,
        workspace_index=WorkspaceIndex.build(p_root, w_root),
    )
    added = [d for d in drifts if d.get("drift_kind") == "added"]
    assert {d["target_file"] for d in added} == {".brain-79/features/auth.md", ".brain-79/features/mfa.md"}

    # Legacy count:0 non-sentinel entry: exactly one added fallback entry.
    p2, w2 = _init_project(tmp_path, sub="drift_legacy")
    _disk_article(w2, "product/overview.md", _product_md([".brain-79/features/*.md"]))
    _disk_article(w2, "features/auth.md", _feature_md("Auth", ["src/auth.py"]))
    save_drift_lock(w2, {"version": "2.0", "articles": {
        "product/overview.md": {"digest": "sha256:1111222233334444", "count": 0, "targets": {}},
    }})
    drifts2 = check_article_drift(
        "product/overview.md", wiki_root=w2, project_root=p2,
        workspace_index=WorkspaceIndex.build(p2, w2),
    )
    assert len(drifts2) == 1
    assert drifts2[0]["drift_kind"] == "added"
    assert drifts2[0].get("fallback_targets") == [".brain-79/features/auth.md"]

    # 1->0 deletion: per-file deleted only, no duplicate missing; update resets to sentinel.
    p3, w3 = _init_project(tmp_path, sub="drift_deleted")
    commit_session(
        writes=[
            {"path": "product/overview.md", "content": _product_md([".brain-79/features/*.md"])},
            {"path": "features/auth.md", "content": _feature_md("Auth", ["src/auth.py"])},
        ],
        wiki_root=w3,
    )
    (w3 / "features" / "auth.md").unlink()
    drifts3 = check_article_drift(
        "product/overview.md", wiki_root=w3, project_root=p3,
        workspace_index=WorkspaceIndex.build(p3, w3),
    )
    kinds = [d["drift_kind"] for d in drifts3]
    assert kinds and all(k == "deleted" for k in kinds), drifts3
    commit_session(
        writes=[{"path": "product/overview.md", "content": _product_md([".brain-79/features/*.md"], body_extra=" Reset.")}],
        wiki_root=w3,
    )
    assert _lock_entry(w3, "product/overview.md") == _SENTINEL
    assert check_article_drift(
        "product/overview.md", wiki_root=w3, project_root=p3,
        workspace_index=WorkspaceIndex.build(p3, w3),
    ) == []

    # merge_drift_lock_files sentinel semantics (generic, no special-casing).
    key = "product/overview.md"
    sentinel = dict(_SENTINEL)
    non_sentinel = {"digest": "sha256:aaaaaaaaaaaaaaaa", "count": 1, "targets": {".brain-79/features/auth.md": "sha256:bbbbbbbbbbbbbbbb"}}

    def run_merge(base: dict, ours: dict, theirs: dict, label: str) -> dict:
        d = tmp_path / f"merge_{label}"
        d.mkdir()
        paths = {}
        for name, articles in (("base", base), ("ours", ours), ("theirs", theirs)):
            fp = d / f"{name}.lock"
            fp.write_text(json.dumps({"version": "2.0", "articles": articles}), encoding="utf-8")
            paths[name] = fp
        assert merge_drift_lock_files(paths["base"], paths["ours"], paths["theirs"]) == 0
        parsed: dict[str, Any] = json.loads(paths["ours"].read_text(encoding="utf-8"))
        merged_raw = parsed["articles"]
        assert isinstance(merged_raw, dict)
        merged: dict[str, Any] = {str(k): v for k, v in merged_raw.items()}
        return merged

    assert run_merge({}, {key: sentinel}, {}, "keep") == {key: sentinel}
    assert run_merge({key: sentinel}, {key: sentinel}, {key: non_sentinel}, "theirs") == {key: non_sentinel}
    assert run_merge({key: sentinel}, {key: sentinel}, {key: sentinel}, "same") == {key: sentinel}
    conflict = run_merge({}, {key: sentinel}, {key: non_sentinel}, "conflict")
    assert conflict == {key: {"conflict": True, "count": 0, "digest": CONFLICT_SENTINEL_DIGEST, "targets": {}}}


# ---------------------------------------------------------------------------
# AC-3
# ---------------------------------------------------------------------------


def _foundational(w_root: Path) -> list:
    return [i for i in check_missing_foundational_articles(w_root) if i.rule == "missing_foundational_article"]


def test_ac3_missing_foundational_corpus_rules(tmp_path: Path) -> None:
    # (a) empty software wiki + SCHEMA-less fixture dir.
    _p, w_root = _init_project(tmp_path, sub="empty")
    assert _foundational(w_root) == []
    bare = tmp_path / "bare_wiki"
    (bare / "features").mkdir(parents=True)
    _disk_article(bare, "features/auth.md", _feature_md("Auth", ["src/auth.py"]))
    assert check_missing_foundational_articles(bare) == []

    # (b) topics-only + retired feature.
    _disk_article(w_root, "topics/research.md", (
        "---\ntype: topic\nsummary: research notes\nstatus: active\nlast_updated: 2026-11-27\n---\n\n# Research\n\nNotes.\n"
    ))
    _disk_article(w_root, "features/old.md", _feature_md("Old", ["src/auth.py"], status="archived"))
    assert _foundational(w_root) == []

    # (c) general profile.
    _p3, w3 = _init_project(tmp_path, profile="general", sub="general_ac3")
    _disk_article(w3, "decisions/d1.md", _decision_md())
    _disk_article(w3, "topics/t1.md", (
        "---\ntype: topic\nsummary: topic notes\nstatus: active\nlast_updated: 2026-11-27\n---\n\n# Topic\n\nNotes.\n"
    ))
    assert _foundational(w3) == []

    # (d) headless software wiki: planned feature + accepted decision.
    _p4, w4 = _init_project(tmp_path, sub="headless")
    _disk_article(w4, "features/auth.md", _feature_md("Auth", ["src/auth.py"], status="planned"))
    _disk_article(w4, "decisions/adr-001.md", _decision_md())
    issues = _foundational(w4)
    by_path = {i.path: i for i in issues}
    assert set(by_path) == {"product", "architecture"}
    assert all(i.severity == "info" for i in issues)
    assert "2 active software article(s)" in by_path["product"].message
    assert 'applies_to: [".brain-79/features/*.md"]' in by_path["product"].actionable
    # Wired into lint_organizational.
    lint_issues = [i for i in lint_organizational(w4) if i.rule == "missing_foundational_article"]
    assert {i.path for i in lint_issues} == {"product", "architecture"}

    # Retired-only product anchor does not satisfy presence.
    _disk_article(w4, "product/old.md", _product_md(None, status="archived"))
    assert "product" in {i.path for i in _foundational(w4)}

    # (e) draft/legacy product and legacy architecture satisfy presence.
    for label, prod_status in (("draft", "draft"), ("legacy", "legacy")):
        _p5, w5 = _init_project(tmp_path, sub=f"anchor_{label}")
        _disk_article(w5, "product/overview.md", _product_md(None, status=prod_status))
        _disk_article(w5, "architecture/overview.md", (
            "---\ntype: architecture\nsummary: architecture overview\nstability: legacy\nlast_updated: 2026-11-27\n---\n\n# Arch\n\n## Overview\n\nBody.\n"
        ))
        _disk_article(w5, "features/auth.md", _feature_md("Auth", ["src/auth.py"]))
        assert _foundational(w5) == [], label
    _p6, w6 = _init_project(tmp_path, sub="anchor_root")
    _disk_article(w6, "root-product.md", _product_md(None))
    _disk_article(w6, "architecture/overview.md", _arch_md(None))
    _disk_article(w6, "features/auth.md", _feature_md("Auth", ["src/auth.py"]))
    assert _foundational(w6) == []

    # (h) nested lint frame: actionable pattern must satisfy the wildcard predicate.
    nested = tmp_path / "nested_proj" / "docs" / ".brain-79"
    (nested / "features").mkdir(parents=True)
    (nested / "SCHEMA.md").write_text(
        "---\nprofile: software\nenforcement: strict\n---\n\n# Schema\n", encoding="utf-8", newline="\n"
    )
    _disk_article(nested, "features/auth.md", _feature_md("Auth", ["src/auth.py"]))
    nested_issues = [i for i in check_missing_foundational_articles(nested) if i.path == "product"]
    assert len(nested_issues) == 1
    m_pat = re.search(r'applies_to: \["([^"]+)"\]', nested_issues[0].actionable)
    assert m_pat is not None
    assert m_pat.group(1) == ".brain-79/features/*.md"
    schema_nested = load_active_schema(nested)
    assert is_intra_wiki_section_wildcard(m_pat.group(1), schema_nested, wiki_rel=".brain-79") is True


def test_ac3_severity_optin_and_invalid_schema(tmp_path: Path) -> None:
    from brain79.core.init_project import sync_schema_file

    _p, w_root = _init_project(tmp_path, sub="sev_warn")
    _disk_article(w_root, "features/auth.md", _feature_md("Auth", ["src/auth.py"], status="planned"))
    (w_root / "SCHEMA.md").write_text(
        "---\nprofile: software\nenforcement: strict\nschema_version: 4\nindex_layout: hierarchical\n"
        "unknown_key_policy: strict\nfoundational_anchor_severity: warning\ncoverage_exclude: []\n---\n\n# Schema\n",
        encoding="utf-8", newline="\n",
    )
    clear_schema_cache()
    assert load_active_schema(w_root).foundational_anchor_severity == "warning"
    issues = _foundational(w_root)
    assert issues and all(i.severity == "warning" for i in issues)
    # sync_schema_file preserves the opt-in on the up-to-date fast path.
    updated, _msg = sync_schema_file(w_root, dry_run=False)
    assert updated is False
    assert "foundational_anchor_severity: warning" in (w_root / "SCHEMA.md").read_text(encoding="utf-8")

    # Upgrade path also preserves it.
    (w_root / "SCHEMA.md").write_text(
        "---\nprofile: software\nenforcement: strict\nschema_version: 2\nfoundational_anchor_severity: warning\n---\n\n# Schema\n",
        encoding="utf-8", newline="\n",
    )
    clear_schema_cache()
    sync_schema_file(w_root, dry_run=False)
    clear_schema_cache()
    assert "foundational_anchor_severity: warning" in (w_root / "SCHEMA.md").read_text(encoding="utf-8")
    assert load_active_schema(w_root).foundational_anchor_severity == "warning"

    # Template documentation.
    import brain79
    template_text = (Path(brain79.__file__).parent / "templates" / "SCHEMA.md").read_text(encoding="utf-8")
    assert "foundational_anchor_severity" in template_text

    # Invalid values raise SchemaConfigError.
    for bad in ("fatal", "true"):
        (w_root / "SCHEMA.md").write_text(
            f"---\nprofile: software\nenforcement: strict\nschema_version: 3\nfoundational_anchor_severity: {bad}\n---\n\n# Schema\n",
            encoding="utf-8", newline="\n",
        )
        clear_schema_cache()
        with pytest.raises(SchemaConfigError) as excinfo:
            load_active_schema(w_root)
        assert excinfo.value.rule == "schema_config_invalid", bad


# ---------------------------------------------------------------------------
# AC-4
# ---------------------------------------------------------------------------


def test_ac4_session_commit_advisories_and_curate(tmp_path: Path) -> None:
    from brain79.cli.dispatch import dispatch_cmd
    from brain79.core.curate import prepare_curation_guide
    import brain79.server as server_module

    p_root, w_root = _init_project(tmp_path, sub="ac4")
    with project_context(p_root, w_root):
        # Step 1 (MCP renderer): decision creation without product anchor.
        out_mcp = server_module.brain79_session_commit(
            writes=[{"path": "decisions/adr-001.md", "content": _decision_md()}],
        )
        assert "### Advisories:" in out_mcp
        assert "[missing_foundational_article] (product)" in out_mcp
        assert "(architecture)" not in out_mcp.split("### Advisories:")[-1]

        # Step 1 (CLI renderer): feature creation without either anchor.
        payload_file = tmp_path / "ac4_payload.json"
        payload_file.write_text(json.dumps({
            "writes": [{"path": "features/app.md", "content": _feature_md("App", ["src/app.py"])}],
        }), encoding="utf-8")
        assert dispatch_cmd("session-commit", ["--file", str(payload_file)]) == 0

    # Direct receipt assertions on a parallel fresh wiki (positive triggers).
    _p2, w2 = _init_project(tmp_path, sub="ac4_receipts")
    r_dec = commit_session(writes=[{"path": "decisions/adr-001.md", "content": _decision_md()}], wiki_root=w2)
    assert r_dec["success"] is True and r_dec["health_status"] == "ok" and r_dec["warnings"] == []
    assert any("(product)" in a for a in r_dec["advisories"])
    assert not any("(architecture)" in a for a in r_dec["advisories"])
    r_feat = commit_session(
        writes=[{"path": "features/app.md", "content": _feature_md("App", ["src/app.py"])}], wiki_root=w2
    )
    assert r_feat["health_status"] == "ok" and r_feat["warnings"] == []
    assert any("(product)" in a for a in r_feat["advisories"])
    assert any("(architecture)" in a for a in r_feat["advisories"])

    # Step 2 negatives on the still-headless wiki.
    r_edit = commit_session(
        edits=[{"path": "features/app.md", "edits": [{"old_text": "Describes App.", "new_text": "Describes the app in detail."}]}],
        wiki_root=w2,
    )
    assert r_edit["advisories"] == [] and r_edit["warnings"] == []
    (_p2 / "src" / "app.py").write_text("def run_app() -> bool:\n    return bool(1)\n", encoding="utf-8", newline="\n")
    r_verified = commit_session(
        verified_articles=[{"path": "features/app.md", "reason": "Internal body refactor with identical public signature"}],
        wiki_root=w2,
    )
    assert r_verified["advisories"] == [] and r_verified["warnings"] == []
    # SPEC-202612 S1/C-2: a handoff-only commit payload now rejects pre-write.
    with pytest.raises(ValueError, match="handoff"):
        commit_session(
            {
                "handoff": {
                    "session_type": "feature", "summary": "handoff only commit",
                    "completed_work": ["Checked the app"], "boot_instruction": "Continue.",
                }
            },
            wiki_root=w2,
        )
    r_changelog = commit_session(
        writes=[{"path": "changelog/v0-1-0.md", "content": (
            "---\ntype: changelog\nsummary: release notes for early version\nversion: 0.1.0\ndate: "
            + _TODAY + f"\nlast_updated: {_TODAY}\n---\n\n# Changelog — 0.1.0\n\nInitial release.\n"
        )}],
        wiki_root=w2,
    )
    assert r_changelog["advisories"] == [] and r_changelog["warnings"] == []
    r_topic = commit_session(
        writes=[{"path": "topics/note.md", "content": (
            "---\ntype: topic\nsummary: research note summary\nstatus: active\nlast_updated: "
            + _TODAY + "\n---\n\n# Note\n\n## Overview\n\nResearch body.\n"
        )}],
        wiki_root=w2,
    )
    assert r_topic["advisories"] == [] and r_topic["warnings"] == []

    # Step 3: curation guide advisory lines.
    guide = prepare_curation_guide(w2)
    assert "> 💡 **Advisory**:" in guide
    assert "foundational product" in guide

    # Step 4: warning severity escalates into warnings.
    (w2 / "SCHEMA.md").write_text(
        "---\nprofile: software\nenforcement: strict\nschema_version: 3\nindex_layout: hierarchical\n"
        "handoff_layout: scoped\nunknown_key_policy: strict\nfoundational_anchor_severity: warning\n---\n\n# Schema\n",
        encoding="utf-8", newline="\n",
    )
    clear_schema_cache()
    r_warn = commit_session(
        writes=[{"path": "features/extra.md", "content": _feature_md("Extra", ["README.md"], status="planned")}],
        wiki_root=w2,
    )
    assert r_warn["health_status"] == "warnings"
    assert any("missing_foundational_article" in w for w in r_warn["warnings"])
    assert r_warn["advisories"] == []

    # Step 5: creating both anchors alongside a feature silences advisories.
    _p3, w3 = _init_project(tmp_path, sub="ac4_anchored")
    r_ok = commit_session(
        writes=[
            {"path": "product/overview.md", "content": _product_md([".brain-79/features/*.md"])},
            {"path": "architecture/overview.md", "content": _arch_md(["src/app.py"])},
            {"path": "features/app.md", "content": _feature_md("App", ["src/app.py"])},
        ],
        wiki_root=w3,
    )
    assert r_ok["advisories"] == [] and r_ok["warnings"] == [] and r_ok["health_status"] == "ok"

    # General profile control: no advisories.
    _p4, w4 = _init_project(tmp_path, profile="general", sub="ac4_general")
    r_gen = commit_session(writes=[{"path": "decisions/adr-001.md", "content": _decision_md()}], wiki_root=w4)
    assert r_gen["advisories"] == [] and r_gen["warnings"] == []


def _set_mtime(path: Path, date_str: str) -> None:
    ts = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    os.utime(path, (ts, ts))


def _catalog_product_md() -> str:
    return (
        "---\ntype: product\nsummary: arcade zero frogger product vision and games catalog\n"
        f"last_updated: {_TODAY}\napplies_to:\n  - \".brain-79/features/*.md\"\n---\n\n"
        "# Product overview\n\n## Overview\n\nArcade Zero product vision: the frogger game catalog and playful conventions.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def test_ac5_orient_banners_and_anchor_inlining(tmp_path: Path) -> None:
    from benchmarks.scale.footprint import parse_orient_output
    from brain79.core.ci_check import run_lifecycle_hook

    # (a) Empty software wiki: no banner, no anchor.
    _pa, wa = _init_project(tmp_path, sub="ac5_empty")
    out_a = orient(wiki_root=wa)
    assert "Missing foundational article" not in out_a
    assert "Foundational Product Anchor" not in out_a

    # (b) Headless wiki: both banners, info-level (orient never blocks).
    _pb, wb = _init_project(tmp_path, sub="ac5_headless")
    _disk_article(wb, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    out_b = orient(wiki_root=wb)
    assert "Missing foundational article (`product/`)" in out_b
    assert "Missing foundational article (`architecture/`)" in out_b

    # (c) Full software wiki, unscoped clean cold start: anchor inlined once.
    pc, wc = _init_project(tmp_path, sub="ac5_full")
    _disk_article(wc, "product/overview.md", _catalog_product_md())
    _disk_article(wc, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    _disk_article(wc, "architecture/engine.md", _arch_md(["src/auth.py"]))
    out_c = orient(wiki_root=wc)
    assert "## 🧭 Foundational Product Anchor" in out_c
    assert "### Product anchor: product/overview.md" in out_c
    assert "frogger game catalog" in out_c
    assert "### === Article: product/overview.md ===" not in out_c
    assert "Missing foundational article" not in out_c
    # SessionStart lifecycle hook surfaces the same anchor.
    hook = run_lifecycle_hook(
        "session-start", client="claude",
        stdin_payload=json.dumps({"cwd": str(pc)}), project_root=pc,
    )
    hook_text = json.dumps(hook)
    assert "### Product anchor: product/overview.md" in hook_text

    # Dirty working tree (unscoped): anchor still inlined after governing header.
    (pc / "scratch.py").write_text("scratch = 1\n", encoding="utf-8", newline="\n")
    out_dirty = orient(wiki_root=wc)
    assert "### Product anchor: product/overview.md" in out_dirty
    assert parse_orient_output(out_dirty).ranked_paths.count("product/overview.md") <= 1

    # Cross-language scoped task missing the product article: anchor inlined,
    # ranked paths unperturbed, product suppressed from the unread list.
    out_task = orient(task="indicarme el listado de juegos disponibles", wiki_root=wc)
    assert "### Product anchor: product/overview.md" in out_task
    assert "product/overview.md" not in parse_orient_output(out_task).ranked_paths
    unread_tail = out_task.split("Unread active articles", 1)[-1] if "Unread active articles" in out_task else ""
    assert '"product/overview.md"' not in unread_tail

    # Task already ranking the product article: exactly one product heading.
    out_ranked = orient(task="Arcade Zero product vision frogger catalog", wiki_root=wc)
    heading_hits = out_ranked.count("### === Article: product/overview.md ===") + out_ranked.count("### Product anchor: product/overview.md")
    assert heading_hits == 1

    # Tier rules: strictly-active alpha beats legacy overview.
    _pt, wt = _init_project(tmp_path, sub="ac5_tier")
    _disk_article(wt, "product/overview.md", _product_md(None, status="legacy"))
    _disk_article(wt, "product/alpha.md", _product_md(None))
    _disk_article(wt, "architecture/engine.md", _arch_md(None))
    _disk_article(wt, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    assert "### Product anchor: product/alpha.md" in orient(wiki_root=wt)

    # Sole draft product is the fallback anchor and silences the banner.
    _pd, wd = _init_project(tmp_path, sub="ac5_draft")
    _disk_article(wd, "product/overview.md", _product_md(None, status="draft"))
    _disk_article(wd, "architecture/engine.md", _arch_md(None))
    _disk_article(wd, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    out_draft = orient(wiki_root=wd)
    assert "### Product anchor: product/overview.md" in out_draft
    assert "Missing foundational article (`product/`)" not in out_draft

    # Archived-only product: no anchor, missing-product banner present.
    _pr, wr = _init_project(tmp_path, sub="ac5_retired")
    _disk_article(wr, "product/overview.md", _product_md(None, status="archived"))
    _disk_article(wr, "architecture/engine.md", _arch_md(None))
    _disk_article(wr, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    out_retired = orient(wiki_root=wr)
    assert "### Product anchor:" not in out_retired
    assert "Missing foundational article (`product/`)" in out_retired

    # Vision is selected when overview is absent.
    _pv, wv = _init_project(tmp_path, sub="ac5_vision")
    _disk_article(wv, "product/vision.md", _product_md(None))
    _disk_article(wv, "architecture/engine.md", _arch_md(None))
    _disk_article(wv, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    assert "### Product anchor: product/vision.md" in orient(wiki_root=wv)


def test_ac5_orient_oversized_corrupt_and_saturated_pointer(tmp_path: Path) -> None:
    # Oversized legacy product degrades to the one-line pointer.
    _p1, w1 = _init_project(tmp_path, sub="ac5_oversized")
    big_body = "padding paragraph for the oversized legacy product manual. " * 500
    _disk_article(w1, "product/overview.md", _product_md(None, status="legacy", body_extra=f"\n\n{big_body}"))
    _disk_article(w1, "architecture/engine.md", _arch_md(None))
    _disk_article(w1, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    out_big = orient(wiki_root=w1)
    assert "> 🧭 **Foundational product anchor**: `product/overview.md`" in out_big
    assert "### Product anchor:" not in out_big
    assert len(out_big) <= 64_000

    # Corrupt UTF-8 product degrades without crashing.
    _p2, w2 = _init_project(tmp_path, sub="ac5_corrupt")
    (w2 / "product").mkdir(parents=True, exist_ok=True)
    (w2 / "product" / "overview.md").write_bytes(b"---\ntype: product\nsummary: broken \xff\xfe\n---\n\n# Broken\n")
    _disk_article(w2, "architecture/engine.md", _arch_md(None))
    _disk_article(w2, "features/frogger.md", _feature_md("Frogger", ["src/auth.py"]))
    out_corrupt = orient(wiki_root=w2)
    assert "### Product anchor:" not in out_corrupt

    # Invalid SCHEMA.md severity propagates SchemaConfigError.
    _p3, w3 = _init_project(tmp_path, sub="ac5_schema_err", extra_schema="foundational_anchor_severity: fatal\n")
    with pytest.raises(SchemaConfigError):
        orient(wiki_root=w3)

    # Saturated budget (manifest non-empty) degrades to the pointer line.
    _p4, w4 = _init_project(tmp_path, sub="ac5_saturated")
    _disk_article(w4, "product/overview.md", _catalog_product_md())
    _disk_article(w4, "architecture/engine.md", _arch_md(["src/auth.py"]))
    pad = "billing manual paragraph with enough repeated text. " * 320
    for idx in range(4):
        billing = (
            "---\ntype: feature\nsummary: billing feature manual\nstatus: shipped\nversion: 0.1.0\n"
            f"last_updated: {_TODAY}\napplies_to:\n  - \"src/auth.py\"\n---\n\n"
            f"# Feature — Billing {idx}\n\n## Overview\n\n{pad}\n\n[← Back to Index](../INDEX.md)\n"
        )
        _disk_article(w4, f"features/billing{idx}.md", billing)
    out_sat = orient(task="billing feature manual", wiki_root=w4)
    assert "Mandatory Reading Manifest" in out_sat
    assert "> 🧭 **Foundational product anchor**: `product/overview.md`" in out_sat
    assert "### Product anchor:" not in out_sat
    assert len(out_sat) <= 64_000


def _migrate_repo(tmp_path: Path, sub: str, *, wiki_name: str = ".brain-79") -> tuple[Path, Path]:
    return _init_project(tmp_path, wiki_name=wiki_name, sub=sub)


def test_ac6_unanchored_lint_and_migrate_anchor_product(tmp_path: Path) -> None:
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.lint_organizational import check_unanchored_product_articles

    # Repo A: safe automatic anchoring (features older than the product article).
    _pa, wa = _init_project(tmp_path, sub="ac6_repo_a")
    _disk_article(wa, "product/overview.md", _product_md(None, last_updated="2026-12-05"))
    _disk_article(wa, "product/personas.md", _product_md(["README.md"], last_updated="2026-12-05"))
    _disk_article(wa, "product/draft-idea.md", _product_md(None, status="draft", last_updated="2026-12-05"))
    _disk_article(wa, "features/auth.md", _feature_md("Auth", ["src/auth.py"], last_updated="2026-12-05"))
    _set_mtime(wa / "features" / "auth.md", "2026-12-01")
    lint_issues = check_unanchored_product_articles(wa)
    assert len(lint_issues) == 1
    assert lint_issues[0].path == "product/overview.md"
    assert lint_issues[0].rule == "unanchored_product_article"
    assert lint_issues[0].severity == "info"
    assert [i.path for i in lint_organizational(wa) if i.rule == "unanchored_product_article"] == ["product/overview.md"]
    # Write-time: product without applies_to is never hard-blocked.
    write_article("product/glossary.md", _product_md(None), wiki_root=wa)
    assert (wa / "product" / "glossary.md").is_file()

    before_dry = (wa / "product" / "overview.md").read_bytes()
    dry_report = migrate_wiki(wa, dry_run=True)
    assert (wa / "product" / "overview.md").read_bytes() == before_dry
    assert "product/overview.md" in dry_report.split("## Skipped")[0]
    apply_report = migrate_wiki(wa, dry_run=False)
    assert "product/overview.md" in apply_report.split("## Skipped")[0]
    meta_a, _ = parse_frontmatter((wa / "product" / "overview.md").read_text(encoding="utf-8"))
    assert meta_a.get("applies_to") == [".brain-79/features/*.md"]
    meta_personas, _ = parse_frontmatter((wa / "product" / "personas.md").read_text(encoding="utf-8"))
    assert meta_personas.get("applies_to") == ["README.md"]
    meta_draft, _ = parse_frontmatter((wa / "product" / "draft-idea.md").read_text(encoding="utf-8"))
    assert not meta_draft.get("applies_to")
    entry_a = _lock_entry(wa, "product/overview.md")
    assert entry_a is not None and entry_a["count"] == 1
    assert ".brain-79/features/auth.md" in entry_a["targets"]
    assert check_unanchored_product_articles(wa) == []

    # Repo C: zero features anchors with the sentinel; custom_wiki parity.
    for wiki_name in (".brain-79", "custom_wiki"):
        tag = wiki_name.strip(".")
        _pc, wc = _init_project(tmp_path, wiki_name=wiki_name, sub=f"ac6_repo_c_{tag}")
        _disk_article(wc, "product/overview.md", _product_md(None, last_updated="2026-12-05"))
        migrate_wiki(wc, dry_run=False)
        meta_c, _ = parse_frontmatter((wc / "product" / "overview.md").read_text(encoding="utf-8"))
        assert meta_c.get("applies_to") == [f"{wiki_name}/features/*.md"]
        assert _lock_entry(wc, "product/overview.md") == _SENTINEL
        assert check_unanchored_product_articles(wc) == []

    # Repo B: newer features block safe anchoring; --anchor-product surfaces drift.
    pb, wb = _init_project(tmp_path, sub="ac6_repo_b")
    _disk_article(wb, "product/overview.md", _product_md(None, last_updated="2026-11-01"))
    _disk_article(wb, "features/new-billing.md", _feature_md("New Billing", ["src/auth.py"], last_updated="2026-11-01"))
    _set_mtime(wb / "features" / "new-billing.md", "2026-12-06")
    skip_report = migrate_wiki(wb, dry_run=False)
    assert "skipped automatic umbrella anchoring" in skip_report
    meta_b, _ = parse_frontmatter((wb / "product" / "overview.md").read_text(encoding="utf-8"))
    assert not meta_b.get("applies_to")
    assert (_lock_entry(wb, "product/overview.md") if (wb / DRIFT_LOCK_FILENAME).is_file() else None) is None
    before_force_dry = (wb / "product" / "overview.md").read_bytes()
    force_dry = migrate_wiki(wb, dry_run=True, anchor_product=True)
    assert "product/overview.md (will surface drift against newer features/*.md)" in force_dry.split("## Skipped")[0]
    assert (wb / "product" / "overview.md").read_bytes() == before_force_dry
    migrate_wiki(wb, dry_run=False, anchor_product=True)
    meta_b2, _ = parse_frontmatter((wb / "product" / "overview.md").read_text(encoding="utf-8"))
    assert meta_b2.get("applies_to") == [".brain-79/features/*.md"]
    assert _lock_entry(wb, "product/overview.md") is None
    drifts_b = check_article_drift(
        "product/overview.md", wiki_root=wb, project_root=pb,
        workspace_index=WorkspaceIndex.build(pb, wb),
    )
    assert drifts_b
    assert any(str(d.get("target_file", "")).endswith("features/new-billing.md") for d in drifts_b)


def test_ac6_migrate_downgrade_primary_and_idempotence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import brain79.core.migration as migration_module
    from brain79.core.frontmatter import parse_frontmatter

    # Repo D: Paso B downgrades oversized overview to legacy; the strictly
    # active vision article is anchored instead in the same pass.
    _pd, wd = _init_project(tmp_path, sub="ac6_repo_d")
    pad = "oversized product manual padding paragraph.\n" * 450
    _disk_article(wd, "product/overview.md", _product_md(None, last_updated="2026-12-05", body_extra=f"\n\n{pad}"))
    _disk_article(wd, "product/vision.md", _product_md(None, last_updated="2026-12-05"))
    _disk_article(wd, "features/auth.md", _feature_md("Auth", ["src/auth.py"], last_updated="2026-12-05"))
    _set_mtime(wd / "features" / "auth.md", "2026-12-01")
    migrate_wiki(wd, dry_run=False)
    meta_overview, _ = parse_frontmatter((wd / "product" / "overview.md").read_text(encoding="utf-8"))
    assert str(meta_overview.get("status", "")).lower() == "legacy"
    assert not meta_overview.get("applies_to")
    meta_vision, _ = parse_frontmatter((wd / "product" / "vision.md").read_text(encoding="utf-8"))
    assert meta_vision.get("applies_to") == [".brain-79/features/*.md"]
    assert _lock_entry(wd, "product/overview.md") is None
    entry_vision = _lock_entry(wd, "product/vision.md")
    assert entry_vision is not None and entry_vision["count"] == 1

    # Cross-day idempotence: second apply (also under a patched next-day
    # clock) reports zero changes and leaves the wiki byte-identical.
    def snapshot(root: Path) -> dict[str, bytes]:
        snap: dict[str, bytes] = {}
        for md_file in sorted(root.rglob("*.md")):
            snap[md_file.relative_to(root).as_posix()] = md_file.read_bytes()
        lock_file = root / DRIFT_LOCK_FILENAME
        if lock_file.is_file():
            snap[DRIFT_LOCK_FILENAME] = lock_file.read_bytes()
        return snap

    before_second = snapshot(wd)
    second = migrate_wiki(wd, dry_run=False)
    assert "## Changes (0)" in second
    assert snapshot(wd) == before_second

    class _NextDayDatetime(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> _NextDayDatetime:
            nxt = datetime.now(tz or timezone.utc) + timedelta(days=1)
            return cls(nxt.year, nxt.month, nxt.day, nxt.hour, nxt.minute, nxt.second, tzinfo=tz or timezone.utc)

    monkeypatch.setattr(migration_module, "datetime", _NextDayDatetime)
    third = migrate_wiki(wd, dry_run=False)
    assert "## Changes (0)" in third
    assert snapshot(wd) == before_second
