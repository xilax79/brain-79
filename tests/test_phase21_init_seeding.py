"""SPEC-202612 Stage 1 tests: init-time foundational seeding (AC-1..AC-5)."""

from __future__ import annotations

from pathlib import Path
import subprocess
from typing import Any

import pytest

from brain79.config import project_context
from brain79.core.ci_check import run_ci_check
from brain79.core.drift import EMPTY_SECTION_WILDCARD_DIGEST, load_drift_lock
from brain79.core.frontmatter import clear_schema_cache, parse_frontmatter
from brain79.core.init_project import init_project, update_project
from brain79.core.lint import collect_wiki_lint_results
from brain79.core.lint_organizational import check_missing_foundational_articles
from brain79.core.migration import migrate_wiki
from brain79.core.orient import orient

_SENTINEL = {"digest": EMPTY_SECTION_WILDCARD_DIGEST, "count": 0, "targets": {}}


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=True)
    return res.stdout.strip()


def _git_repo(p_root: Path) -> None:
    _git(p_root, "init")
    _git(p_root, "config", "user.email", "test@example.com")
    _git(p_root, "config", "user.name", "Test User")


def _commit_all(p_root: Path, msg: str = "initial") -> None:
    _git(p_root, "add", "-A")
    _git(p_root, "commit", "-m", msg)


def _init(p_root: Path, w_root: Path, **kwargs: Any) -> None:
    with project_context(p_root, w_root):
        init_project(p_root, install_git_hooks_flag=False, auto_git_init=False, **kwargs)
    clear_schema_cache()


def _assert_strict_lint_clean(w_root: Path) -> None:
    result = collect_wiki_lint_results(w_root)
    blocking = [i for i in result.org_issues if i.severity in ("error", "warning")]
    assert result.status == "OK", result
    assert not result.broken_links, result.broken_links
    assert not result.structural_errors, result.structural_errors
    assert blocking == [], [(i.rule, i.path, i.severity) for i in blocking]


def _read_article(w_root: Path, rel: str) -> tuple[dict, str]:
    content = (w_root / rel).read_text(encoding="utf-8")
    meta, body = parse_frontmatter(content)
    return meta, body


def test_ac1_fresh_software_init_seeds_both_anchors(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    p_root = tmp_path / "frogger"
    p_root.mkdir()
    (p_root / "README.md").write_text(
        "# Frogger Arcade\n\nA frog-crossing arcade game about dodging traffic.\n",
        encoding="utf-8",
        newline="\n",
    )
    (p_root / "src" / "engine").mkdir(parents=True)
    (p_root / "src" / "engine" / "frogger.js").write_text(
        "export const tick = () => true;\n", encoding="utf-8", newline="\n"
    )
    _git_repo(p_root)
    w_root = p_root / ".brain-79"

    _init(p_root, w_root, profile="software", enforcement="strict")
    out = capsys.readouterr().out

    assert (w_root / "product" / "overview.md").is_file()
    assert (w_root / "architecture" / "overview.md").is_file()
    assert "product/overview.md" in out
    assert "architecture/overview.md" in out

    p_meta, _ = _read_article(w_root, "product/overview.md")
    assert p_meta["type"] == "product"
    assert p_meta["applies_to"] == [".brain-79/features/*.md"]
    assert p_meta["summary"] == p_meta["summary"].lower()
    assert not p_meta["summary"].istitle()

    a_meta, _ = _read_article(w_root, "architecture/overview.md")
    assert a_meta["type"] == "architecture"
    assert a_meta["applies_to"]
    assert a_meta["applies_to"][0] == ".brain-79/features/*.md"
    assert a_meta["summary"] == a_meta["summary"].lower()
    assert not a_meta["summary"].istitle()
    assert a_meta["last_updated"] == p_meta["last_updated"]

    _assert_strict_lint_clean(w_root)
    report = run_ci_check(project_root=p_root, enforcement="strict")
    assert report.exit_code == 0, report.issues

    lock = load_drift_lock(w_root)
    assert lock is not None
    assert lock["articles"].get("product/overview.md") == _SENTINEL
    assert lock["articles"].get("architecture/overview.md") == _SENTINEL

    with project_context(p_root, w_root):
        orient_out = orient(wiki_root=w_root)
    assert "### Product anchor: product/overview.md" in orient_out
    assert "missing_foundational_article" not in orient_out


def test_ac1_seeding_failure_retry_seeds_both_anchors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-1 regression: a seeding failure must not strand a half-created wiki.

    The first init raises and leaves no wiki_root behind; a plain retry then
    re-enters the fresh-create path and seeds both foundational articles.
    """
    import brain79.core.wiki as wiki_module

    p_root = tmp_path / "retry_proj"
    p_root.mkdir()
    (p_root / "README.md").write_text("# Frogger Arcade\n\nA frog-crossing game.\n", encoding="utf-8", newline="\n")
    w_root = p_root / ".brain-79"

    real_write_many = wiki_module.write_many_articles
    calls = {"n": 0}

    def _fail_once(*args: Any, **kwargs: Any) -> Any:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("injected seeding failure")
        return real_write_many(*args, **kwargs)

    monkeypatch.setattr(wiki_module, "write_many_articles", _fail_once)
    with pytest.raises(RuntimeError, match="injected seeding failure"):
        _init(p_root, w_root, profile="software", enforcement="strict")
    assert not w_root.exists()
    clear_schema_cache()

    _init(p_root, w_root, profile="software", enforcement="strict")
    assert (w_root / "product" / "overview.md").is_file()
    assert (w_root / "architecture" / "overview.md").is_file()
    _assert_strict_lint_clean(w_root)


def test_ac2_generic_minimum_skeleton_without_project_info(tmp_path: Path) -> None:
    p_root = tmp_path / "bare"
    p_root.mkdir()
    w_root = p_root / ".brain-79"

    _init(p_root, w_root, profile="software", enforcement="strict")

    for rel in ("product/overview.md", "architecture/overview.md"):
        meta, body = _read_article(w_root, rel)
        assert meta["summary"] == meta["summary"].lower()
        assert not meta["summary"].istitle()
        assert "TODO" in body
        assert "Frogger" not in body
        assert "bare" not in body
    _assert_strict_lint_clean(w_root)


def test_ac3_readme_info_used_verbatim(tmp_path: Path) -> None:
    p_root = tmp_path / "frogger"
    p_root.mkdir()
    paragraph = "A frog-crossing game where a frog dodges traffic on a busy road."
    readme_text = f"# Frogger Arcade\n\n{paragraph}\n"
    (p_root / "README.md").write_text(readme_text, encoding="utf-8", newline="\n")
    w_root = p_root / ".brain-79"

    _init(p_root, w_root, profile="software", enforcement="strict")

    _, body = _read_article(w_root, "product/overview.md")
    assert "Frogger Arcade" in body
    assert "frog-crossing game where a frog dodges traffic" in body
    # No capability claims absent from the README: every substantive body line
    # (headings, TODO placeholders, and template boilerplate excluded) must be
    # drawn verbatim from the README source text.
    boilerplate_allowlist = {"[← Back to Index](../INDEX.md)"}
    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "TODO" in line or line in boilerplate_allowlist:
            continue
        assert line in readme_text, line
    _assert_strict_lint_clean(w_root)


def test_ac3_custom_wiki_and_garbled_readme_fallback(tmp_path: Path) -> None:
    p_root = tmp_path / "frogger_core_proj"
    p_root.mkdir()
    (p_root / "pyproject.toml").write_text(
        '[project]\nname = "frogger-core"\n', encoding="utf-8", newline="\n"
    )
    (p_root / "README.md").write_bytes(b"\xff\xfe\x00 garbled \x80\x81 no heading here")
    w_root = p_root / "custom_wiki"

    _init(p_root, w_root, profile="software", enforcement="strict")

    p_meta, body = _read_article(w_root, "product/overview.md")
    assert p_meta["applies_to"] == ["custom_wiki/features/*.md"]
    assert "frogger-core" in body
    _assert_strict_lint_clean(w_root)


def test_ac4_general_profile_and_reinit_create_nothing(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    # (a) general profile: zero seeded articles, stdout names none.
    gen_root = tmp_path / "general_proj"
    gen_root.mkdir()
    gen_wiki = gen_root / ".brain-79"
    _init(gen_root, gen_wiki, profile="general")
    out_general = capsys.readouterr().out
    assert not (gen_wiki / "product" / "overview.md").exists()
    assert not (gen_wiki / "architecture" / "overview.md").exists()
    assert "product/overview.md" not in out_general
    assert "architecture/overview.md" not in out_general

    # (b) re-init over a fresh software wiki with a user-edited seed: byte-identical.
    p_root = tmp_path / "software_proj"
    p_root.mkdir()
    (p_root / "README.md").write_text("# Frogger Arcade\n\nA frog-crossing game.\n", encoding="utf-8", newline="\n")
    w_root = p_root / ".brain-79"
    _init(p_root, w_root, profile="software", enforcement="strict")
    capsys.readouterr()
    seeded = w_root / "product" / "overview.md"
    seeded.write_text(seeded.read_text(encoding="utf-8") + "\nUser edit.\n", encoding="utf-8", newline="\n")

    def _snapshot() -> dict[str, bytes]:
        snap: dict[str, bytes] = {}
        for path in sorted(w_root.rglob("*")):
            # Transient locks live under .locks/ (excluded via path parts);
            # drift.lock stays in the snapshot so a re-init rewriting it fails here.
            if path.is_file() and ".locks" not in path.parts:
                snap[path.relative_to(w_root).as_posix()] = path.read_bytes()
        return snap

    before = _snapshot()
    assert "drift.lock" in before  # F-2: the seeded product file is inside the snapshot
    _init(p_root, w_root, profile="software", enforcement="strict")
    out_reinit = capsys.readouterr().out
    assert _snapshot() == before
    assert "product/overview.md" not in out_reinit
    assert "architecture/overview.md" not in out_reinit


def test_ac5_brownfield_surfaces_create_nothing(tmp_path: Path) -> None:
    p_root = tmp_path / "headless"
    p_root.mkdir()
    w_root = p_root / ".brain-79"
    for d in ("features", "product", "architecture", "decisions", "topics", "changelog", "handoffs"):
        (w_root / d).mkdir(parents=True)
    (w_root / "INDEX.md").write_text(
        "---\ntype: navigation\nlast_updated: 2026-12-01\n---\n\n# Project index\n\n## Quick navigation\n",
        encoding="utf-8",
        newline="\n",
    )
    (w_root / "SCHEMA.md").write_text(
        "---\nprofile: software\nenforcement: strict\nschema_version: 3\n"
        "index_layout: hierarchical\nhandoff_layout: scoped\n---\n\n# Schema\n",
        encoding="utf-8",
        newline="\n",
    )
    (p_root / "roman_time.py").write_text("def to_roman(n: int) -> str:\n    return str(n)\n", encoding="utf-8", newline="\n")
    _git_repo(p_root)
    _commit_all(p_root)
    clear_schema_cache()
    from brain79.core.wiki import write_article

    with project_context(p_root, w_root):
        write_article(
            "features/roman-time.md",
            "---\ntype: feature\nsummary: roman time conversion feature\nstatus: shipped\nversion: 0.1.0\n"
            'applies_to:\n  - "roman_time.py"\nlast_updated: 2026-12-13\n---\n\n# Roman time\n\n## Overview\n\nConverts numbers.\n\n[← Back to Index](../INDEX.md)\n',
            wiki_root=w_root,
        )
    clear_schema_cache()
    _commit_all(p_root, "add roman-time feature")

    migrate_wiki(w_root, dry_run=False)
    with project_context(p_root, w_root):
        update_project(p_root)
    clear_schema_cache()

    for section in ("product", "architecture"):
        articles = [
            p for p in (w_root / section).glob("*.md") if not p.name.startswith("INDEX")
        ]
        assert articles == [], (section, articles)
    assert not (w_root / "product" / "overview.md").exists()
    assert not (w_root / "architecture" / "overview.md").exists()

    issues = check_missing_foundational_articles(w_root)
    missing = {i.path: i for i in issues if i.rule == "missing_foundational_article"}
    assert set(missing) == {"product", "architecture"}, [(i.rule, i.path) for i in issues]
    assert all(i.severity == "info" for i in missing.values())

    result = collect_wiki_lint_results(w_root)
    blocking = [i for i in result.org_issues if i.severity in ("error", "warning")]
    assert blocking == [], [(i.rule, i.path, i.severity) for i in blocking]
    _commit_all(p_root, "post-migrate")
    report = run_ci_check(project_root=p_root, enforcement="strict")
    assert report.exit_code == 0, report.issues
