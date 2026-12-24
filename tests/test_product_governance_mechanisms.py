"""Product governance mechanisms tests (SPEC-202612 Stage S1: AC-1..AC-5)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from brain79.core.ast_guards import register_inspector, unregister_extensions
from brain79.core.ast_guards.base import SignatureDiff
from brain79.core.frontmatter import (
    ValidationError,
    clear_schema_cache,
    load_active_schema,
    parse_frontmatter,
    validate_frontmatter,
)
from brain79.core.doctor import DoctorCheck, DoctorReport
from brain79.core.drift import (
    DRIFT_LOCK_VERSION,
    compute_applies_to_manifest,
    load_drift_lock,
    save_drift_lock,
)
from brain79.core.lint_organizational import check_article_atomicity, lint_organizational
from brain79.core.migration import migrate_wiki
from brain79.core.session_commit import commit_session
from brain79.core.validation import validate_article_content
from brain79.core.wiki import write_article

BASE_SHA = "8c700afcce240ba613eb79d02b99f7c5b15b1255"

# E5 re-anchoring (SPEC-202612-content-synchronization C-27, E4 Amendment 2
# precedent): candidate-diff confinement is measured against the E5 stage
# base and admits the E5 content-synchronization paths only. BASE_SHA stays
# the frozen colon-migration synthesis base above; the sole colon admission
# for E5 is the current-state governance bullet in
# test_colon_migration_is_synthesis_preserving.
E5_BASE_SHA = "8a52d494059c603ecac4e3c2392b494909cebcaf"
CANDIDATE_SHA = "9728aef3d2149ff6c56cf8b09350e051fe0a6da5"


def _init_project(tmp_path: Path, *, enforcement: str = "strict") -> tuple[Path, Path]:
    p_root = tmp_path / "proj"
    w_root = p_root / ".brain-79"
    (w_root / "features").mkdir(parents=True)
    (w_root / "decisions").mkdir(parents=True)
    (w_root / "architecture").mkdir(parents=True)
    (p_root / "src").mkdir(parents=True)
    (w_root / "INDEX.md").write_text(
        "---\ntype: navigation\nlast_updated: 2026-11-27\n---\n\n# Project index\n\n## Quick navigation\n",
        encoding="utf-8",
        newline="\n",
    )
    (w_root / "SCHEMA.md").write_text(
        f"---\nprofile: software\nenforcement: {enforcement}\n---\n\n# Schema\n",
        encoding="utf-8",
        newline="\n",
    )
    return p_root, w_root


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args], cwd=str(cwd), capture_output=True, text=True, check=True
    )
    return res.stdout.strip()


def _feature_md(title: str, applies_to: list[str], body_text: str) -> str:
    lines = "\n".join(f"  - {p}" for p in applies_to)
    return (
        "---\n"
        "type: feature\n"
        "summary: feature summary for testing\n"
        "status: shipped\n"
        "version: 0.1.0\n"
        "last_updated: 2026-11-27\n"
        f"applies_to:\n{lines}\n"
        "---\n\n"
        f"# Feature — {title}\n\n"
        "## Overview\n\n"
        f"{body_text}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _seed(
    tmp_path: Path,
    name: str,
    src_rel: str,
    src_content: str,
    article_rel: str,
    article_content: str,
) -> tuple[Path, Path]:
    sub = tmp_path / name
    p_root, w_root = _init_project(sub)
    _git(p_root, "init")
    _git(p_root, "config", "user.email", "test@example.com")
    _git(p_root, "config", "user.name", "Test User")
    src_path = p_root / src_rel
    src_path.parent.mkdir(parents=True, exist_ok=True)
    src_path.write_text(src_content, encoding="utf-8", newline="\n")
    write_article(article_rel, article_content, wiki_root=w_root)
    _git(p_root, "add", ".")
    _git(p_root, "commit", "-m", "initial")
    return p_root, w_root


def _set_src(p_root: Path, src_rel: str, content: str) -> None:
    path = p_root / src_rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


GREET_BASE = "def greet(name: str) -> str:\n    return name\n"
GREET_NEW = "def greet(name: str, greeting: str) -> str:\n    return greeting + name\n"
GREET_RENDERING = "def greet(name, greeting) -> str"


# ---------------------------------------------------------------------------
# AC-1 / C-1, C-4, C-5, C-7, C-8, C-9
# ---------------------------------------------------------------------------


def test_guard_c_generic_prose_write_rejected(tmp_path: Path) -> None:
    prose = "Greets a person warmly."
    p_root, w_root = _seed(
        tmp_path, "prose", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], prose),
    )
    _set_src(p_root, "src/greet.py", GREET_NEW)
    touched = _feature_md("Greet", ["src/greet.py"], "Greets a person very warmly now.")
    with pytest.raises(ValidationError) as exc_info:
        commit_session(
            writes=[{"path": "features/greet.md", "content": touched}],
            wiki_root=w_root,
        )
    assert exc_info.value.rule == "guard_c_signature_missing"
    assert "src/greet.py" in exc_info.value.message
    assert GREET_RENDERING in exc_info.value.message

    # Edits path (C-7): a prose-only edit rejects; a documenting edit passes.
    p2, w2 = _seed(
        tmp_path, "edits", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], "Greets a person."),
    )
    _set_src(p2, "src/greet.py", GREET_NEW)
    with pytest.raises(ValidationError) as exc_edits:
        commit_session(
            edits=[{
                "path": "features/greet.md",
                "edits": [{"old_text": "Greets a person.", "new_text": "Greets a person warmly."}],
            }],
            wiki_root=w2,
        )
    assert exc_edits.value.rule == "guard_c_signature_missing"
    assert "src/greet.py" in exc_edits.value.message
    assert GREET_RENDERING in exc_edits.value.message

    res_edits = commit_session(
        edits=[{
            "path": "features/greet.md",
            "edits": [{
                "old_text": "Greets a person.",
                "new_text": "Via `def greet(name, greeting) -> str`.",
            }],
        }],
        wiki_root=w2,
    )
    assert res_edits["success"] is True


def test_guard_c_documented_signature_write_passes(tmp_path: Path) -> None:
    p_root, w_root = _seed(
        tmp_path, "doc", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], "Greets a person."),
    )
    _set_src(p_root, "src/greet.py", GREET_NEW)
    documented = _feature_md(
        "Greet", ["src/greet.py"],
        "Greets a person via `def greet(name, greeting) -> str`.",
    )
    res = commit_session(
        writes=[{"path": "features/greet.md", "content": documented}],
        wiki_root=w_root,
    )
    assert res["success"] is True

    # Nested-paren default documented mention (C-5/C-10 acceptance case).
    p2, w2 = _seed(
        tmp_path, "nested", "src/f.py", "def f(a: int) -> int:\n    return a\n",
        "features/f.md", _feature_md("F", ["src/f.py"], "Computes f."),
    )
    _set_src(p2, "src/f.py", "def f(a, b) -> int:\n    return a\n")
    nested_doc = _feature_md("F", ["src/f.py"], "Computes via `f(a=(1, 2), b)`.")
    res2 = commit_session(
        writes=[{"path": "features/f.md", "content": nested_doc}],
        wiki_root=w2,
    )
    assert res2["success"] is True


# ---------------------------------------------------------------------------
# AC-2 / C-2, C-3, C-6, C-8, C-10
# ---------------------------------------------------------------------------


def test_guard_c_verified_article_already_documenting_passes(tmp_path: Path) -> None:
    p_root, w_root = _seed(
        tmp_path, "ver", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], "Greets a person."),
    )
    _set_src(p_root, "src/greet.py", GREET_NEW)
    # On-disk article already documents the new signature (edited outside writes).
    (w_root / "features/greet.md").write_text(
        _feature_md("Greet", ["src/greet.py"], "Via `def greet(name, greeting) -> str`."),
        encoding="utf-8", newline="\n",
    )
    res = commit_session(
        verified_articles=[
            {"path": "features/greet.md", "reason": "Article already documents the new greet signature."}
        ],
        wiki_root=w_root,
    )
    assert res["success"] is True


def test_guard_c_method_rename_and_removal_rendering(tmp_path: Path) -> None:
    cache_base = (
        "class Cache:\n"
        "    timeout: int = 30\n\n"
        "    def get(self, key: str) -> str:\n"
        "        return key\n"
    )
    cache_renamed = (
        "class Cache:\n"
        "    timeout: int = 30\n\n"
        "    def fetch(self, key: str) -> str:\n"
        "        return key\n"
    )
    # Rename: required rendering is only the new method (C-2/C-4).
    p_root, w_root = _seed(
        tmp_path, "rename", "src/cache.py", cache_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p_root, "src/cache.py", cache_renamed)
    prose = _feature_md("Cache", ["src/cache.py"], "Caches values very well.")
    with pytest.raises(ValidationError) as exc_info:
        commit_session(writes=[{"path": "features/cache.md", "content": prose}], wiki_root=w_root)
    assert exc_info.value.rule == "guard_c_signature_missing"
    assert "Cache.fetch(self, key) -> str" in exc_info.value.message
    assert "Cache.get" not in exc_info.value.message

    documented = _feature_md("Cache", ["src/cache.py"], "Via `Cache.fetch(self, key) -> str`.")
    res = commit_session(writes=[{"path": "features/cache.md", "content": documented}], wiki_root=w_root)
    assert res["success"] is True

    # Removed-only on the verified-only path blocks under strict (C-6/C-10).
    p2, w2 = _seed(
        tmp_path, "removed", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], "Greets a person."),
    )
    _set_src(p2, "src/greet.py", "def _private() -> int:\n    return 0\n")
    with pytest.raises(ValidationError) as exc2:
        commit_session(
            verified_articles=[
                {"path": "features/greet.md", "reason": "Signature removal needs no article update at all."}
            ],
            wiki_root=w2,
        )
    assert exc2.value.rule == "verified_article_public_signature_changed"
    assert "def greet(name) -> str" in exc2.value.message
    assert "src/greet.py" in exc2.value.message

    # Var difference + cross-class negative (C-5).
    cache_var_new = cache_base.replace("timeout: int", "timeout: str")
    p3, w3 = _seed(
        tmp_path, "var", "src/cache.py", cache_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p3, "src/cache.py", cache_var_new)
    cross = _feature_md("Cache", ["src/cache.py"], "Documents `Other.var timeout` only.")
    with pytest.raises(ValidationError) as exc3:
        commit_session(writes=[{"path": "features/cache.md", "content": cross}], wiki_root=w3)
    assert exc3.value.rule == "guard_c_signature_missing"
    assert "Cache.var timeout" in exc3.value.message
    positive = _feature_md("Cache", ["src/cache.py"], "Documents `Cache.var timeout` here.")
    res3 = commit_session(writes=[{"path": "features/cache.md", "content": positive}], wiki_root=w3)
    assert res3["success"] is True

    # Empty class addition renders `class <Class>` (C-2/C-5).
    p4, w4 = _seed(
        tmp_path, "emptyclass", "src/mod.py", "def existing() -> int:\n    return 1\n",
        "features/mod.md", _feature_md("Mod", ["src/mod.py"], "Existing module."),
    )
    _set_src(p4, "src/mod.py", "def existing() -> int:\n    return 1\n\n\nclass Foo:\n    pass\n")
    prose4 = _feature_md("Mod", ["src/mod.py"], "Existing module, expanded.")
    with pytest.raises(ValidationError) as exc4:
        commit_session(writes=[{"path": "features/mod.md", "content": prose4}], wiki_root=w4)
    assert exc4.value.rule == "guard_c_signature_missing"
    assert "class Foo" in exc4.value.message
    assert "src/mod.py" in exc4.value.message
    documented4 = _feature_md("Mod", ["src/mod.py"], "Defines `class Foo` here.")
    res4 = commit_session(writes=[{"path": "features/mod.md", "content": documented4}], wiki_root=w4)
    assert res4["success"] is True

    # Nested-paren default mention (C-5/C-10 acceptance case, duplicated here).
    p5, w5 = _seed(
        tmp_path, "nested2", "src/f.py", "def f(a: int) -> int:\n    return a\n",
        "features/f.md", _feature_md("F", ["src/f.py"], "Computes f."),
    )
    _set_src(p5, "src/f.py", "def f(a, b) -> int:\n    return a\n")
    nested_doc5 = _feature_md("F", ["src/f.py"], "Computes via `f(a=(1, 2), b)`.")
    res5 = commit_session(writes=[{"path": "features/f.md", "content": nested_doc5}], wiki_root=w5)
    assert res5["success"] is True

    # Plain class assignment var change (C-2): timeout 10 -> 20 renders Cache.var timeout.
    plain_base = (
        "class Cache:\n"
        "    timeout = 10\n\n"
        "    def get(self, key: str) -> str:\n"
        "        return key\n"
    )
    p6, w6 = _seed(
        tmp_path, "plainvar", "src/cache.py", plain_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p6, "src/cache.py", plain_base.replace("timeout = 10", "timeout = 20"))
    prose6 = _feature_md("Cache", ["src/cache.py"], "Caches values very well.")
    with pytest.raises(ValidationError) as exc6:
        commit_session(writes=[{"path": "features/cache.md", "content": prose6}], wiki_root=w6)
    assert exc6.value.rule == "guard_c_signature_missing"
    assert "Cache.var timeout" in exc6.value.message
    documented6 = _feature_md("Cache", ["src/cache.py"], "Documents `Cache.var timeout` here.")
    res6 = commit_session(writes=[{"path": "features/cache.md", "content": documented6}], wiki_root=w6)
    assert res6["success"] is True

    # Plain class assignment var addition: cross-class documentation does not satisfy it.
    # The baseline revision has no plain timeout attribute yet.
    add_base = (
        "class Cache:\n\n"
        "    def get(self, key: str) -> str:\n"
        "        return key\n"
    )
    add_current = (
        "class Cache:\n"
        "    timeout = 10\n\n"
        "    def get(self, key: str) -> str:\n"
        "        return key\n"
    )
    p7, w7 = _seed(
        tmp_path, "plainadd", "src/cache.py", add_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p7, "src/cache.py", add_current)
    cross7 = _feature_md("Cache", ["src/cache.py"], "Documents `Other.var timeout` only.")
    with pytest.raises(ValidationError) as exc7:
        commit_session(writes=[{"path": "features/cache.md", "content": cross7}], wiki_root=w7)
    assert exc7.value.rule == "guard_c_signature_missing"
    assert "Cache.var timeout" in exc7.value.message

    # Annotated initializer change (C-2): timeout: int = 10 -> 20 is a var difference.
    ann_base = cache_base.replace("timeout: int = 30", "timeout: int = 10")
    p8, w8 = _seed(
        tmp_path, "anninit", "src/cache.py", ann_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p8, "src/cache.py", ann_base.replace("timeout: int = 10", "timeout: int = 20"))
    prose8 = _feature_md("Cache", ["src/cache.py"], "Caches values very well.")
    with pytest.raises(ValidationError) as exc8:
        commit_session(writes=[{"path": "features/cache.md", "content": prose8}], wiki_root=w8)
    assert exc8.value.rule == "guard_c_signature_missing"
    assert "Cache.var timeout" in exc8.value.message
    documented8 = _feature_md("Cache", ["src/cache.py"], "Documents `Cache.var timeout` here.")
    res8 = commit_session(writes=[{"path": "features/cache.md", "content": documented8}], wiki_root=w8)
    assert res8["success"] is True

    # Annotated addition still rejects (base has no annotated timeout yet).
    add_ann_current = ann_base
    p9, w9 = _seed(
        tmp_path, "annadd", "src/cache.py", add_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p9, "src/cache.py", add_ann_current)
    prose9 = _feature_md("Cache", ["src/cache.py"], "Caches values very well.")
    with pytest.raises(ValidationError) as exc9:
        commit_session(writes=[{"path": "features/cache.md", "content": prose9}], wiki_root=w9)
    assert exc9.value.rule == "guard_c_signature_missing"
    assert "Cache.var timeout" in exc9.value.message

    # Value-less annotation unchanged: identical annotation is no var difference.
    valueless_base = ann_base.replace("timeout: int = 10", "timeout: int")
    p10, w10 = _seed(
        tmp_path, "annless", "src/cache.py", valueless_base,
        "features/cache.md", _feature_md("Cache", ["src/cache.py"], "Caches values."),
    )
    _set_src(p10, "src/cache.py", valueless_base.replace("return key", "return key.strip()"))
    prose10 = _feature_md("Cache", ["src/cache.py"], "Caches values very well.")
    res10 = commit_session(writes=[{"path": "features/cache.md", "content": prose10}], wiki_root=w10)
    assert res10["success"] is True


class _StubInspector:
    """Minimal non-Python inspector: one signature string per line."""

    extensions: tuple[str, ...] = (".svc",)
    language: str = "stubsvc"

    def extract_signatures(self, source_code: str) -> dict[str, str]:
        sigs: dict[str, str] = {}
        for line in source_code.splitlines():
            line = line.strip()
            if line and "(" in line:
                sigs[line.split("(", 1)[0].strip()] = " ".join(line.split())
        return sigs

    def compare_sources(self, base_source: str, current_source: str, rel_path: str) -> SignatureDiff:
        base = self.extract_signatures(base_source)
        curr = self.extract_signatures(current_source)
        if base != curr:
            return SignatureDiff(True, f"changed public signature in {rel_path}")
        return SignatureDiff(False, "")


def test_guard_c_non_python_rendering(tmp_path: Path) -> None:
    register_inspector(_StubInspector())
    try:
        p_root, w_root = _seed(
            tmp_path, "svc", "src/greet.svc", "greet(name: string): string\n",
            "features/greet.md", _feature_md("Greet", ["src/greet.svc"], "Greets a person."),
        )
        _set_src(p_root, "src/greet.svc", "greet(name:   string,   greeting: string): string\n")
        prose = _feature_md("Greet", ["src/greet.svc"], "Greets a person very warmly.")
        with pytest.raises(ValidationError) as exc_info:
            commit_session(writes=[{"path": "features/greet.md", "content": prose}], wiki_root=w_root)
        assert exc_info.value.rule == "guard_c_signature_missing"
        assert "greet(name: string, greeting: string): string" in exc_info.value.message

        documented = _feature_md(
            "Greet", ["src/greet.svc"],
            "Via `greet(name: string, greeting: string): string`.",
        )
        res = commit_session(writes=[{"path": "features/greet.md", "content": documented}], wiki_root=w_root)
        assert res["success"] is True
    finally:
        unregister_extensions((".svc",))


def test_guard_c_writes_precedence_over_verified(tmp_path: Path) -> None:
    # Both written and verified: on-disk body is prose-only, new body documents. Passes (C-6).
    p_root, w_root = _seed(
        tmp_path, "prec", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], "Greets a person."),
    )
    _set_src(p_root, "src/greet.py", GREET_NEW)
    documented = _feature_md(
        "Greet", ["src/greet.py"], "Via `def greet(name, greeting) -> str` now."
    )
    res = commit_session(
        writes=[{"path": "features/greet.md", "content": documented}],
        verified_articles=[
            {"path": "features/greet.md", "reason": "Also verified while documenting the new signature."}
        ],
        wiki_root=w_root,
    )
    assert res["success"] is True

    # Removed-only both-path case passes under strict (C-6).
    p2, w2 = _seed(
        tmp_path, "precrm", "src/greet.py", GREET_BASE,
        "features/greet.md", _feature_md("Greet", ["src/greet.py"], "Greets a person."),
    )
    _set_src(p2, "src/greet.py", "def _private() -> int:\n    return 0\n")
    touched = _feature_md("Greet", ["src/greet.py"], "Greets a person very warmly.")
    res2 = commit_session(
        writes=[{"path": "features/greet.md", "content": touched}],
        verified_articles=[
            {"path": "features/greet.md", "reason": "Removal documented by the accompanying write."}
        ],
        wiki_root=w2,
    )
    assert res2["success"] is True


# ---------------------------------------------------------------------------
# AC-3 / C-11..C-14
# ---------------------------------------------------------------------------


def _decision_md(applies_block: str) -> str:
    return (
        "---\n"
        "type: decision\n"
        "summary: a test decision\n"
        "status: proposed\n"
        "date: 2026-11-27\n"
        "deciders:\n"
        "  - tester\n"
        "last_updated: 2026-11-27\n"
        f"{applies_block}"
        "---\n\n"
        "# ADR — Test decision\n\n"
        "## Status\n\nProposed.\n\n"
        "## Context\n\nContext text.\n\n"
        "## Decision\n\nDecision text.\n\n"
        "## Consequences\n\nConsequence text.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def test_decision_applies_to_rejected_at_write_and_lint(tmp_path: Path) -> None:
    p_root, w_root = _init_project(tmp_path / "dec")
    (p_root / "src" / "a.py").write_text("def a() -> int:\n    return 1\n", encoding="utf-8", newline="\n")
    schema = load_active_schema(w_root)
    bad = _decision_md("applies_to:\n  - src/a.py\n")
    meta, _body = parse_frontmatter(bad)
    with pytest.raises(ValidationError) as exc_info:
        validate_frontmatter(meta, "decisions/adr-test.md", schema=schema)
    assert any(i["rule"] == "decision_applies_to_forbidden" for i in exc_info.value.issues)

    for ok_block in ("", "applies_to: []\n"):
        ok_meta, _ = parse_frontmatter(_decision_md(ok_block))
        validate_frontmatter(ok_meta, "decisions/adr-test.md", schema=schema)
    none_meta, _ = parse_frontmatter(_decision_md("applies_to:\n"))
    validate_frontmatter(none_meta, "decisions/adr-test.md", schema=schema)

    # session_commit rejects and writes nothing.
    with pytest.raises(ValidationError) as exc_commit:
        commit_session(
            writes=[{"path": "decisions/adr-test.md", "content": bad}],
            wiki_root=w_root,
        )
    assert "applies_to" in str(exc_commit.value)
    assert not (w_root / "decisions/adr-test.md").exists()

    # Lint flags it as an error naming the path.
    (w_root / "decisions/adr-test.md").write_text(bad, encoding="utf-8", newline="\n")
    issues = lint_organizational(w_root)
    matching = [
        i for i in issues
        if i.rule == "decision_applies_to_forbidden" and i.path == "decisions/adr-test.md"
    ]
    assert matching and all(i.severity == "error" for i in matching)


def test_repository_decisions_have_no_applies_to() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    probe = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "-e", f"{BASE_SHA}^{{commit}}"],
        capture_output=True,
    )
    if probe.returncode != 0:
        pytest.skip(f"stage base {BASE_SHA[:7]} not in this history (squash-merged)")
    wiki_root = repo_root / ".brain-79"
    for md_file in sorted((wiki_root / "decisions").glob("*.md")):
        meta, _ = parse_frontmatter(md_file.read_text(encoding="utf-8"))
        assert "applies_to" not in meta, f"{md_file.name} declares applies_to"

    for stem_prefix in ("adr-010", "adr-011", "adr-012", "adr-013"):
        candidates = sorted((wiki_root / "decisions").glob(f"{stem_prefix}-*.md"))
        assert candidates, f"missing candidate for {stem_prefix}"
        md_file = candidates[0]
        rel = f".brain-79/decisions/{md_file.name}"
        res = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"{BASE_SHA}:{rel}"],
            capture_output=True, text=True,
        )
        assert res.returncode == 0, f"base {BASE_SHA} unresolvable for {rel}: {res.stderr}"
        base_meta, _ = parse_frontmatter(res.stdout)
        cand_meta, _ = parse_frontmatter(md_file.read_text(encoding="utf-8"))
        assert cand_meta.get("related") == base_meta.get("related"), md_file.name


def test_migrate_strips_decision_applies_to_preserving_related(tmp_path: Path) -> None:
    """C-13: migrate strips decision applies_to, preserves related bytes, drops the lock entry, and is a no-op on pass 2."""
    p_root, w_root = _init_project(tmp_path / "mig")
    (p_root / "src" / "a.py").write_text("def a() -> int:\n    return 1\n", encoding="utf-8", newline="\n")
    dig, cnt, tgts = compute_applies_to_manifest(["src/a.py"], p_root, w_root)
    inline_rel = "related: [architecture/a.md, decisions/adr-001-x.md]"
    block_rel = "related:\n  - architecture/a.md\n  - decisions/adr-001-x.md"
    articles: dict[str, str] = {}
    for name, rel_block in (("adr-inline", inline_rel), ("adr-block", block_rel)):
        content = _decision_md("applies_to:\n  - src/a.py\n").replace(
            "last_updated: 2026-11-27\n",
            f"last_updated: 2026-11-27\n{rel_block}\n",
        )
        rel_path = f"decisions/{name}.md"
        articles[rel_path] = content
        (w_root / rel_path).write_text(content, encoding="utf-8", newline="\n")
    save_drift_lock(
        w_root,
        {
            "version": DRIFT_LOCK_VERSION,
            "articles": {
                rel_path: {"digest": dig, "count": cnt, "targets": tgts}
                for rel_path in articles
            },
        },
    )

    migrate_wiki(w_root, dry_run=False)

    for rel_path, rel_block in (
        ("decisions/adr-inline.md", inline_rel),
        ("decisions/adr-block.md", block_rel),
    ):
        text = (w_root / rel_path).read_text(encoding="utf-8")
        meta, _body = parse_frontmatter(text)
        assert "applies_to" not in meta, rel_path
        assert rel_block in text, rel_path
    locked = load_drift_lock(w_root)
    assert locked is not None
    for rel_path in articles:
        assert rel_path not in locked["articles"]

    before = {rel_path: (w_root / rel_path).read_bytes() for rel_path in articles}
    report2 = migrate_wiki(w_root, dry_run=False)
    for rel_path in articles:
        assert f"{rel_path}: up-to-date" in report2
        assert f"- {rel_path}\n" not in report2
        assert (w_root / rel_path).read_bytes() == before[rel_path]


def test_migrate_preserves_decision_related_block_with_blank_line(tmp_path: Path) -> None:
    """C-13 regression: a blank line inside the related block must not truncate it on splice."""
    p_root, w_root = _init_project(tmp_path / "migblank")
    (p_root / "src" / "a.py").write_text("def a() -> int:\n    return 1\n", encoding="utf-8", newline="\n")
    dig, cnt, tgts = compute_applies_to_manifest(["src/a.py"], p_root, w_root)
    rel_block = "related:\n  - architecture/a.md\n\n  - decisions/adr-001-x.md"
    content = _decision_md("applies_to:\n  - src/a.py\n").replace(
        "last_updated: 2026-11-27\n",
        f"last_updated: 2026-11-27\n{rel_block}\n",
    )
    rel_path = "decisions/adr-blank.md"
    (w_root / rel_path).write_text(content, encoding="utf-8", newline="\n")
    save_drift_lock(
        w_root,
        {
            "version": DRIFT_LOCK_VERSION,
            "articles": {rel_path: {"digest": dig, "count": cnt, "targets": tgts}},
        },
    )

    migrate_wiki(w_root, dry_run=False)

    text = (w_root / rel_path).read_text(encoding="utf-8")
    meta, _body = parse_frontmatter(text)
    assert "applies_to" not in meta
    assert meta.get("related") == ["architecture/a.md", "decisions/adr-001-x.md"]
    assert rel_block in text
    locked = load_drift_lock(w_root)
    assert locked is not None
    assert rel_path not in locked["articles"]

    before = (w_root / rel_path).read_bytes()
    report2 = migrate_wiki(w_root, dry_run=False)
    assert f"{rel_path}: up-to-date" in report2
    assert (w_root / rel_path).read_bytes() == before


# ---------------------------------------------------------------------------
# AC-4 / C-15, C-16
# ---------------------------------------------------------------------------


def _architecture_md(name: str, applies_to: list[str]) -> str:
    lines = "\n".join(f"  - {p}" for p in applies_to)
    return (
        "---\n"
        "type: architecture\n"
        "summary: architecture summary for testing\n"
        "stability: stable\n"
        "last_updated: 2026-11-27\n"
        f"applies_to:\n{lines}\n"
        "---\n\n"
        f"# Architecture — {name}\n\n"
        "## Overview\n\n"
        "Overview text.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def test_roadmap_inter_section_wildcard_lint(tmp_path: Path) -> None:
    p_root, w_root = _init_project(tmp_path / "road")
    (p_root / "docs").mkdir(parents=True, exist_ok=True)
    (p_root / "docs" / "wiki-quality-plan-implementation.md").write_text(
        "# Plan\n", encoding="utf-8", newline="\n"
    )
    (w_root / "architecture/roadmap-x.md").write_text(
        _architecture_md("Roadmap X", [".brain-79/features/*.md"]), encoding="utf-8", newline="\n"
    )
    (w_root / "architecture/roadmap-own.md").write_text(
        _architecture_md("Roadmap Own", [".brain-79/architecture/*.md"]), encoding="utf-8", newline="\n"
    )
    (w_root / "architecture/roadmap-explicit.md").write_text(
        _architecture_md("Roadmap Explicit", ["docs/wiki-quality-plan-implementation.md"]),
        encoding="utf-8", newline="\n",
    )
    (w_root / "architecture/plain.md").write_text(
        _architecture_md("Plain", [".brain-79/features/*.md"]), encoding="utf-8", newline="\n"
    )
    issues = lint_organizational(w_root)
    flagged = {i.path for i in issues if i.rule == "roadmap_inter_section_wildcard"}
    assert "architecture/roadmap-x.md" in flagged
    assert "architecture/roadmap-own.md" not in flagged
    assert "architecture/roadmap-explicit.md" not in flagged
    assert "architecture/plain.md" not in flagged
    assert all(
        i.severity == "error"
        for i in issues
        if i.rule == "roadmap_inter_section_wildcard" and i.path == "architecture/roadmap-x.md"
    )


# ---------------------------------------------------------------------------
# AC-5 / C-17..C-21
# ---------------------------------------------------------------------------


def _sized_feature(target_bytes: int) -> str:
    template = (
        "---\n"
        "type: feature\n"
        "summary: sized feature for testing\n"
        "status: shipped\n"
        "version: 0.1.0\n"
        "last_updated: 2026-11-27\n"
        "---\n\n"
        "# Feature — Sized\n\n"
        "## Overview\n\n"
        "{pad}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )
    pad_len = target_bytes - len(template.format(pad="").encode("utf-8"))
    assert pad_len > 0
    content = template.format(pad="a" * pad_len)
    assert len(content.encode("utf-8")) == target_bytes
    return content


def test_unified_size_rule_exempts_decisions_everywhere(tmp_path: Path) -> None:
    from brain79.core.validation import ARTICLE_SIZE_EXEMPT_DIRS, NEAR_ARTICLE_BYTES_THRESHOLD

    assert set(ARTICLE_SIZE_EXEMPT_DIRS) == {"decisions", "changelog", "handoffs", "_raw", ".locks"}
    assert NEAR_ARTICLE_BYTES_THRESHOLD == 17408

    p_root, w_root = _init_project(tmp_path / "size")
    big_body = "padding " * 3000
    content = (
        "---\n"
        "type: decision\n"
        "summary: a large test decision\n"
        "status: proposed\n"
        "date: 2026-11-27\n"
        "deciders:\n"
        "  - tester\n"
        "last_updated: 2026-11-27\n"
        "---\n\n"
        "# ADR — Large decision\n\n"
        "## Status\n\nProposed.\n\n"
        "## Context\n\n"
        f"{big_body}\n\n"
        "## Decision\n\nDecision text.\n\n"
        "## Consequences\n\nConsequence text.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )
    assert len(content.encode("utf-8")) > 20480
    # Write path accepts.
    validate_article_content("decisions/adr-big.md", content, wiki_root=w_root)
    # Lint emits no article_too_large for it.
    (w_root / "decisions/adr-big.md").write_text(content, encoding="utf-8", newline="\n")
    issues = lint_organizational(w_root)
    assert not any(
        i.rule == "article_too_large" and i.path == "decisions/adr-big.md" for i in issues
    )


def test_near_byte_ceiling_boundary(tmp_path: Path) -> None:
    p_root, w_root = _init_project(tmp_path / "near")

    at_threshold = _sized_feature(17408)
    (w_root / "features/near.md").write_text(at_threshold, encoding="utf-8", newline="\n")
    issues = check_article_atomicity(w_root)
    near = [i for i in issues if i.rule == "near_byte_ceiling" and i.path == "features/near.md"]
    assert near and near[0].severity == "info"
    assert "17408" in near[0].message and "20480" in near[0].message

    # A write at exactly the threshold is accepted.
    validate_article_content("features/near.md", at_threshold, wiki_root=w_root)

    below = _sized_feature(17407)
    (w_root / "features/near.md").write_text(below, encoding="utf-8", newline="\n")
    issues_below = check_article_atomicity(w_root)
    assert not any(
        i.rule == "near_byte_ceiling" and i.path == "features/near.md" for i in issues_below
    )

    # None on the candidate repository wiki.
    repo_wiki = Path(__file__).resolve().parents[1] / ".brain-79"
    repo_issues = check_article_atomicity(repo_wiki)
    assert not any(i.rule == "near_byte_ceiling" for i in repo_issues)


# ---------------------------------------------------------------------------
# AC-6 / C-27, C-28, C-30, C-31
# ---------------------------------------------------------------------------


def _doctor_protocol_sync(p_root: Path, w_root: Path) -> tuple[DoctorCheck, DoctorReport]:
    from brain79.core.doctor import run_doctor

    report = run_doctor(project_root=p_root, wiki_root=w_root)
    check = next(c for c in report.checks if c.category == "protocol_sync")
    return check, report


def test_doctor_schema_parity_warns_on_divergence_and_passes_when_synced(tmp_path: Path) -> None:
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.init_project import init_project

    def _fresh(name: str) -> tuple[Path, Path]:
        proj = tmp_path / name
        proj.mkdir(parents=True)
        init_project(proj, auto_git_init=False)
        clear_schema_cache()
        return proj, proj / ".brain-79"

    # Synced fixture: fresh init copies the template SCHEMA verbatim.
    p_sync, w_sync = _fresh("synced")
    check_sync, report_sync = _doctor_protocol_sync(p_sync, w_sync)
    assert check_sync.status == "ok"
    assert len(report_sync.checks) == 9

    # Value-only divergence (presence equal) stays ok.
    p_val, w_val = _fresh("valuediff")
    schema_val = w_val / "SCHEMA.md"
    schema_val.write_text(
        schema_val.read_text(encoding="utf-8").replace("enforcement: strict", "enforcement: balanced"),
        encoding="utf-8", newline="\n",
    )
    clear_schema_cache()
    check_val, _ = _doctor_protocol_sync(p_val, w_val)
    assert check_val.status == "ok"

    # Missing canonical key warns by name, with no extra DoctorCheck.
    p_miss, w_miss = _fresh("missing")
    schema_miss = w_miss / "SCHEMA.md"
    schema_miss.write_text(
        schema_miss.read_text(encoding="utf-8").replace("enforcement: strict\n", ""),
        encoding="utf-8", newline="\n",
    )
    clear_schema_cache()
    check_miss, report_miss = _doctor_protocol_sync(p_miss, w_miss)
    assert check_miss.status == "warning"
    assert "enforcement" in check_miss.message
    assert "update-project" in (check_miss.actionable or "")
    assert len(report_miss.checks) == 9

    # Changed Allowed Enums cell for product/ warns naming the directory.
    p_enum, w_enum = _fresh("enumdiff")
    schema_enum = w_enum / "SCHEMA.md"
    enum_text = schema_enum.read_text(encoding="utf-8")
    enum_lines = enum_text.splitlines()
    for idx, line in enumerate(enum_lines):
        if line.startswith("| `product/`"):
            enum_lines[idx] = line.replace(
                "`status`: draft, active, archived, deprecated, superseded, legacy",
                "`status`: draft, active",
            )
            break
    else:
        raise AssertionError("product/ quick-navigation row not found in fixture SCHEMA.md")
    schema_enum.write_text("\n".join(enum_lines) + "\n", encoding="utf-8", newline="\n")
    clear_schema_cache()
    check_enum, _ = _doctor_protocol_sync(p_enum, w_enum)
    assert check_enum.status == "warning"
    assert "product/" in check_enum.message
    assert "status" in check_enum.message
    assert check_enum.actionable is not None
    assert "update-project" not in check_enum.actionable
    assert "manually" in check_enum.actionable.lower()


def test_sync_schema_file_fills_missing_canonical_keys_v4(tmp_path: Path) -> None:
    """F-1: a v4 SCHEMA missing canonical template keys is repaired by sync, then converged."""
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.init_project import init_project, sync_schema_file

    proj = tmp_path / "syncfill"
    proj.mkdir(parents=True)
    init_project(proj, auto_git_init=False)
    w_root = proj / ".brain-79"
    schema_path = w_root / "SCHEMA.md"
    text = schema_path.read_text(encoding="utf-8")
    text = text.replace("enforcement: strict", "enforcement: balanced")
    text = text.replace("foundational_anchor_severity: info\n", "")
    text = text.replace("coverage_exclude: []\n", "")
    schema_path.write_text(text, encoding="utf-8", newline="\n")
    clear_schema_cache()

    changed, _msg = sync_schema_file(w_root, dry_run=False)
    assert changed is True
    meta, _body = parse_frontmatter(schema_path.read_text(encoding="utf-8"))
    assert meta["enforcement"] == "balanced"  # existing value preserved
    assert meta["foundational_anchor_severity"] == "info"
    assert meta["coverage_exclude"] == []

    check, _report = _doctor_protocol_sync(proj, w_root)
    assert check.status == "ok"

    changed_again, _msg2 = sync_schema_file(w_root, dry_run=False)
    assert changed_again is False


def test_sync_schema_file_fills_each_canonical_key_individually(tmp_path: Path) -> None:
    """F-1 cycle 2: every canonical key missing individually is filled from the template."""
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.init_project import init_project, sync_schema_file

    template_values = {
        "profile": "software",
        "index_layout": "hierarchical",
        "unknown_key_policy": "strict",
        "enforcement": "strict",
        "foundational_anchor_severity": "info",
        "coverage_exclude": [],
    }
    for key, expected in template_values.items():
        proj = tmp_path / f"fill_{key}"
        proj.mkdir(parents=True)
        init_project(proj, auto_git_init=False)
        w_root = proj / ".brain-79"
        schema_path = w_root / "SCHEMA.md"
        lines = [
            line for line in schema_path.read_text(encoding="utf-8").splitlines()
            if not line.startswith(f"{key}:")
        ]
        schema_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        clear_schema_cache()
        changed, _msg = sync_schema_file(w_root, dry_run=False)
        assert changed is True, key
        meta, _body = parse_frontmatter(schema_path.read_text(encoding="utf-8"))
        assert meta[key] == expected, key
        check, _report = _doctor_protocol_sync(proj, w_root)
        assert check.status == "ok", (key, check.message)
        changed_again, _msg2 = sync_schema_file(w_root, dry_run=False)
        assert changed_again is False, key


def test_sync_schema_file_minimal_v4_no_synthesis(tmp_path: Path) -> None:
    """Minimal v3-derived marker (both layout keys absent) stays byte-untouched."""
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.init_project import init_project, sync_schema_file

    proj = tmp_path / "minimal"
    proj.mkdir(parents=True)
    init_project(proj, auto_git_init=False)
    w_root = proj / ".brain-79"
    schema_path = w_root / "SCHEMA.md"
    minimal = "---\nprofile: software\nschema_version: 4\n---\n\n# Schema\n"
    schema_path.write_text(minimal, encoding="utf-8", newline="\n")
    clear_schema_cache()
    changed, _msg = sync_schema_file(w_root, dry_run=False)
    assert changed is False
    assert schema_path.read_text(encoding="utf-8") == minimal


def test_doctor_enum_parity_ignores_extensions_table(tmp_path: Path) -> None:
    """F-2: Allowed Enums parsing stops at the Quick navigation section end."""
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.init_project import init_project

    proj = tmp_path / "enumext"
    proj.mkdir(parents=True)
    init_project(proj, auto_git_init=False)
    w_root = proj / ".brain-79"
    schema_path = w_root / "SCHEMA.md"
    schema_path.write_text(
        schema_path.read_text(encoding="utf-8")
        + "\n## Project-specific schema extensions\n\n"
        "| Directory | Required `type` | Required Fields | Allowed Enums | Purpose |\n"
        "|-----------|-----------------|-----------------|---------------|---------|\n"
        "| `product/` | `product` | `type` | `status`: only-this | Custom row |\n",
        encoding="utf-8", newline="\n",
    )
    clear_schema_cache()
    check, _report = _doctor_protocol_sync(proj, w_root)
    assert check.status == "ok"


def test_doctor_docstring_states_nine_point() -> None:
    from brain79.core.doctor import run_doctor

    doc = run_doctor.__doc__ or ""
    assert "9-point" in doc
    assert "7-point" not in doc


# ---------------------------------------------------------------------------
# AC-7 / C-32, C-33
# ---------------------------------------------------------------------------


def test_lint_report_plus_n_more_line() -> None:
    from brain79.core.lint import _format_report
    from brain79.core.lint_organizational import OrganizationalIssue

    def _infos(count: int) -> list[OrganizationalIssue]:
        return [
            OrganizationalIssue(
                rule="near_byte_ceiling",
                path=f"features/f{i}.md",
                line=None,
                severity="info",
                message="sized article",
                actionable="split it",
            )
            for i in range(count)
        ]

    report57 = _format_report(
        status="OK",
        timeout_reached=False,
        broken_links=[],
        namespace_violations=[],
        structural_errors=[],
        orphans=[],
        org_issues=_infos(57),
    )
    assert "Info (57)" in report57
    assert "+7 more" in report57

    report50 = _format_report(
        status="OK",
        timeout_reached=False,
        broken_links=[],
        namespace_violations=[],
        structural_errors=[],
        orphans=[],
        org_issues=_infos(50),
    )
    assert "Info (50)" in report50
    assert "more" not in report50


# ---------------------------------------------------------------------------
# AC-8 / C-22..C-26
# ---------------------------------------------------------------------------


def _coverage_fixture(tmp_path: Path, coverage_line: str | None) -> tuple[Path, Path]:
    p_root, w_root = _init_project(tmp_path)
    if coverage_line is not None:
        extra = f"coverage_exclude: {coverage_line}\n"
        (w_root / "SCHEMA.md").write_text(
            "---\nprofile: software\nenforcement: strict\n" + extra + "---\n\n# Schema\n",
            encoding="utf-8", newline="\n",
        )
        clear_schema_cache()
    (p_root / "src").mkdir(parents=True, exist_ok=True)
    (p_root / "src" / "a.py").write_text("def a() -> int:\n    return 1\n", encoding="utf-8", newline="\n")
    (p_root / "src" / "b.py").write_text("def b() -> int:\n    return 2\n", encoding="utf-8", newline="\n")
    (p_root / "tests").mkdir(parents=True, exist_ok=True)
    (p_root / "tests" / "test_x.py").write_text("def test_x() -> None:\n    pass\n", encoding="utf-8", newline="\n")
    fixture_dir = p_root / "benchmarks" / "anti_rot" / "fixture" / "src"
    fixture_dir.mkdir(parents=True, exist_ok=True)
    (fixture_dir / "fx.py").write_text("def fx() -> int:\n    return 3\n", encoding="utf-8", newline="\n")
    nested = p_root / "sub"
    (nested / ".brain-79").mkdir(parents=True, exist_ok=True)
    (nested / ".brain-79" / "SCHEMA.md").write_text("---\nprofile: software\n---\n\n# Nested schema\n", encoding="utf-8", newline="\n")
    (nested / "src").mkdir(parents=True, exist_ok=True)
    (nested / "src" / "nested.py").write_text("def nested() -> int:\n    return 4\n", encoding="utf-8", newline="\n")
    (w_root / "features" / "a.md").write_text(
        _feature_md("A", ["src/a.py"], "Covers a."), encoding="utf-8", newline="\n"
    )
    return p_root, w_root


def _uncovered_paths(w_root: Path) -> set[str]:
    from brain79.core.lint_organizational import check_uncovered_source_files

    return {
        i.path for i in check_uncovered_source_files(w_root)
        if i.rule == "uncovered_source_files"
    }


def test_coverage_exclude_absent_key_behaves_as_today(tmp_path: Path) -> None:
    from brain79.core.lint_organizational import check_uncovered_source_files

    _p_root, w_root = _coverage_fixture(tmp_path / "absent", None)
    schema = load_active_schema(w_root)
    assert schema.coverage_exclude == []
    assert schema.coverage_exclude_present is False
    assert _uncovered_paths(w_root) == {
        "src/b.py",
        "benchmarks/anti_rot/fixture/src/fx.py",
        "sub/src/nested.py",
    }


def test_coverage_exclude_present_excludes_fixture_and_nested(tmp_path: Path) -> None:
    _p_root, w_root = _coverage_fixture(tmp_path / "present", "[benchmarks/anti_rot/fixture/**]")
    schema = load_active_schema(w_root)
    assert schema.coverage_exclude == ["benchmarks/anti_rot/fixture/**"]
    assert schema.coverage_exclude_present is True
    assert _uncovered_paths(w_root) == {"src/b.py"}


def test_coverage_exclude_glob_prefix_patterns(tmp_path: Path) -> None:
    """F-3: glob-metacharacter /** prefixes route through the pattern matcher."""
    cases = [
        ("[bench/*/**]", "bench/a/y.py", "bench/a/y.py"),
        ('["**/a/**"]', "x/a/y.py", "x/a/y.py"),
        ("[/bench/**]", "bench/y.py", "bench/y.py"),
        ("[./bench/**]", "bench/y.py", "bench/y.py"),
        ("[/**]", "bench/y.py", "bench/y.py"),
    ]
    for idx, (pattern_yaml, rel_file, excluded_path) in enumerate(cases):
        p_root, w_root = _coverage_fixture(tmp_path / f"glob{idx}", pattern_yaml)
        target = p_root / rel_file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("def y() -> int:\n    return 5\n", encoding="utf-8", newline="\n")
        uncovered = _uncovered_paths(w_root)
        assert excluded_path not in uncovered, (pattern_yaml, uncovered)
        if pattern_yaml == "[/**]":
            assert uncovered == set(), pattern_yaml
        else:
            assert "src/b.py" in uncovered, pattern_yaml


def test_doctor_derived_state_nongit_aggregates_cache_and_drift_warnings(tmp_path: Path) -> None:
    """F-5: non-Git branch names both drift ordering and missing .cache/ entry."""
    from brain79.core.doctor import run_doctor
    from brain79.core.init_project import init_project

    proj = tmp_path / "nongit"
    proj.mkdir(parents=True)
    init_project(proj, auto_git_init=False)
    gi_path = proj / ".brain-79" / ".gitignore"
    lines = [ln for ln in gi_path.read_text(encoding="utf-8").splitlines() if ln.strip() != ".cache/"]
    star = lines.index("*.lock")
    neg = lines.index("!drift.lock")
    lines[star], lines[neg] = lines[neg], lines[star]
    gi_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    report = run_doctor(project_root=proj, wiki_root=proj / ".brain-79")
    check = next(c for c in report.checks if c.category == "derived_state_tracking")
    assert check.status == "warning"
    assert "!drift.lock" in check.message
    assert ".cache/" in check.message


def test_coverage_exclude_invalid_shape_rejected(tmp_path: Path) -> None:
    from brain79.core.frontmatter import SchemaConfigError

    for idx, bad_value in enumerate(("benchmarks/**", "[123]", "[ok.py, 7]")):
        _p_root, w_root = _coverage_fixture(tmp_path / f"bad{idx}", bad_value)
        with pytest.raises(SchemaConfigError) as exc_info:
            load_active_schema(w_root)
        assert exc_info.value.rule == "schema_config_invalid"
        clear_schema_cache()

    _p_root, w_root = _coverage_fixture(tmp_path / "empty", "[]")
    schema = load_active_schema(w_root)
    assert schema.coverage_exclude == []
    assert schema.coverage_exclude_present is True
    # Present-but-empty still activates the predicate: nested paths are
    # excluded, while the fixture path (no patterns) remains uncovered.
    assert _uncovered_paths(w_root) == {
        "src/b.py",
        "benchmarks/anti_rot/fixture/src/fx.py",
    }


def test_coverage_parity_lint_and_stats_on_repository() -> None:
    from brain79.core.stats import compute_stats

    repo_root = Path(__file__).resolve().parents[1]
    wiki_root = repo_root / ".brain-79"
    clear_schema_cache()
    expected = {
        "benchmarks/__init__.py",
        "benchmarks/anti_rot/contracts/__init__.py",
        "benchmarks/anti_rot/contracts/runner.py",
        "benchmarks/anti_rot/contracts/specs.py",
    }
    assert _uncovered_paths(wiki_root) == expected
    report = compute_stats(project_root=repo_root, wiki_root=wiki_root)
    cov = report.coverage
    assert cov["ungoverned_workspace_files"] == 4
    assert cov["governed_workspace_files"] + cov["ungoverned_workspace_files"] == cov["total_workspace_files"]


# ---------------------------------------------------------------------------
# AC-9 / C-34..C-36 (mechanism half; candidate .gitignore asserted after migration)
# ---------------------------------------------------------------------------


def test_cache_gitignore_entry_and_doctor_coverage(tmp_path: Path) -> None:
    from brain79.core.doctor import run_doctor
    from brain79.core.init_project import DERIVED_STATE_GITIGNORE_ENTRIES, init_project, sync_wiki_gitignore

    assert ".cache/" in DERIVED_STATE_GITIGNORE_ENTRIES

    # Repair: existing file lacking .cache/ gains it, preserving lines and order.
    _p_root, w_root = _init_project(tmp_path / "repair")
    gi_path = w_root / ".gitignore"
    gi_path.write_text(".locks/\n*.lock\n!drift.lock\ncustom-line\n", encoding="utf-8", newline="\n")
    changed, _msg = sync_wiki_gitignore(w_root, dry_run=False)
    assert changed is True
    lines = [ln.strip() for ln in gi_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert ".cache/" in lines
    assert "custom-line" in lines
    assert lines.index("!drift.lock") > lines.index("*.lock")

    # Fresh init includes .cache/.
    proj = tmp_path / "fresh"
    proj.mkdir(parents=True)
    init_project(proj, auto_git_init=False)
    fresh_gi = (proj / ".brain-79" / ".gitignore").read_text(encoding="utf-8")
    assert ".cache/" in fresh_gi.splitlines()

    # Doctor warns naming .cache/ on a fixture lacking the entry.
    proj2 = tmp_path / "docwarn"
    proj2.mkdir(parents=True)
    init_project(proj2, auto_git_init=False)
    gi2 = proj2 / ".brain-79" / ".gitignore"
    kept = [ln for ln in gi2.read_text(encoding="utf-8").splitlines() if ln.strip() != ".cache/"]
    gi2.write_text("\n".join(kept) + "\n", encoding="utf-8", newline="\n")
    report = run_doctor(project_root=proj2, wiki_root=proj2 / ".brain-79")
    check = next(c for c in report.checks if c.category == "derived_state_tracking")
    assert check.status == "warning"
    assert ".cache/" in check.message

    # Candidate repository .gitignore contains .cache/ (post-migration).
    repo_gi = Path(__file__).resolve().parents[1] / ".brain-79" / ".gitignore"
    assert ".cache/" in repo_gi.read_text(encoding="utf-8").splitlines()


# ---------------------------------------------------------------------------
# AC-10 / C-29, C-30, C-37..C-39 (repository-state half asserted after migrations)
# ---------------------------------------------------------------------------


def _bullet_colon_changed_lines(text: str) -> list[str]:
    import re as _re

    from brain79.core.frontmatter import normalize_bullet_colons
    from brain79.core.validation import _mask_code_fences

    pattern = _re.compile(r"^\s*[-*+]\s+\*\*[^*]+\*\*:\s+")
    masked = _mask_code_fences(text)
    normalized = normalize_bullet_colons(text)
    return [
        line for line, norm_line in zip(masked.splitlines(), normalized.splitlines(), strict=False)
        if pattern.search(line) and norm_line != line
    ]


def _iter_candidate_articles(wiki_root: Path) -> list[Path]:
    out: list[Path] = []
    for md_file in sorted(wiki_root.rglob("*.md")):
        rel = md_file.relative_to(wiki_root).as_posix()
        parts = rel.split("/")
        if parts[0] in ("_raw", "handoffs", ".locks", ".cache"):
            continue
        if parts[-1].startswith("INDEX") or rel == "SCHEMA.md":
            continue
        out.append(md_file)
    return out


def _base_tree_articles() -> dict[str, str] | None:
    res = subprocess.run(
        ["git", "-C", str(Path(__file__).resolve().parents[1]), "ls-tree", "-r", "--name-only", BASE_SHA, "--", ".brain-79"],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        return None
    repo_root = Path(__file__).resolve().parents[1]
    articles: dict[str, str] = {}
    for rel in res.stdout.splitlines():
        if not rel.endswith(".md"):
            continue
        wiki_rel = rel.removeprefix(".brain-79/")
        parts = wiki_rel.split("/")
        if parts[0] in ("_raw", "handoffs", ".locks", ".cache"):
            continue
        if parts[-1].startswith("INDEX") or wiki_rel == "SCHEMA.md":
            continue
        show = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"{BASE_SHA}:{rel}"],
            capture_output=True, text=True,
        )
        if show.returncode != 0:
            return None
        articles[wiki_rel] = show.stdout
    return articles


def test_repository_wiki_has_no_capital_after_bullet_colon() -> None:
    base_articles = _base_tree_articles()
    if base_articles is None:
        pytest.skip(f"base {BASE_SHA} unresolvable")
    base_counts = {rel: len(_bullet_colon_changed_lines(text)) for rel, text in base_articles.items()}
    base_counts = {rel: n for rel, n in base_counts.items() if n}
    assert sum(base_counts.values()) == 98
    assert len(base_counts) == 23

    repo_wiki = Path(__file__).resolve().parents[1] / ".brain-79"
    candidate_total = sum(
        len(_bullet_colon_changed_lines(md_file.read_text(encoding="utf-8")))
        for md_file in _iter_candidate_articles(repo_wiki)
    )
    assert candidate_total == 0


def _strip_for_synthesis(text: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    in_fm = bool(lines and lines[0] == "---")
    skipping_key_block = False
    for idx, line in enumerate(lines):
        if idx == 0 and in_fm:
            out.append(line)
            continue
        if in_fm and line == "---":
            in_fm = False
            skipping_key_block = False
            out.append(line)
            continue
        if in_fm:
            if line.startswith("last_updated:"):
                continue
            if line.startswith("applies_to:"):
                skipping_key_block = True
                continue
            if skipping_key_block and (line.startswith((" ", "\t")) or line.startswith("-")):
                continue
            skipping_key_block = False
        out.append(line)
    return "\n".join(out)


def test_colon_migration_is_synthesis_preserving() -> None:
    base_articles = _base_tree_articles()
    if base_articles is None:
        pytest.skip(f"base {BASE_SHA} unresolvable")
    from brain79.core.frontmatter import normalize_bullet_colons

    # Exact C-40 ripple additions/extentions admitted for the umbrella
    # articles the E3 stages legitimately edited, plus the E5 signature-depth
    # admissions (C-27 colon-migration re-anchoring); all other articles must
    # match the transformed base lines literally (F-2 exact equality).
    c40_added_lines: dict[str, list[str]] = {
        "architecture/current-state.md": [
            "- **Decision records carry no governance targets**: decision articles record context through `related` links instead of `applies_to` patterns, keeping the immutable audit trail outside code-target drift tracking.",
            "- **Doctor SCHEMA parity**: `protocol_sync` warns when canonical SCHEMA keys or Allowed Enums cells diverge from the bundled template, naming each divergent key or directory inside the existing check.",
            "- **Shared coverage universe**: lint and stats compute source coverage over one candidate universe, and SCHEMA `coverage_exclude` patterns plus nested-wiki ancestors collapse fixture and vendored false positives.",
            "- **Bundled template and root index governance**: the six `src/brain79/templates/*.md` templates are governed by `features/project-upgrade-and-multi-harness-doctor.md`, and `llms.txt` is governed here, so editing either drifts the owning article through `drift.lock`.",
            "- **Signature reference depth**: living manuals render real public signatures (`name(first_param, ...)`) for owned modules, keeping signature presence checks anchored in maintained prose.",
            "- **Scoped supersession metadata**: successor ADRs carry `supersedes:` frontmatter while replaced ADRs keep `status: accepted` with a scoped Status note, so orientation cost stays zero without retiring standing clauses.",
        ],
        "features/transitive-drift-and-ripple-guards.md": [
            "| `guard_c_signature_missing` | `session_commit.py` | Blocks writes/edits whose body omits a required public signature rendering under strict enforcement |",
            "- **Weighted expansion**: 1-hop `decisions/` links from the first-cap primaries score `min(25.0, 0.25 * source_score)`, deduplicated against every primary and merged below any `path:` primary before truncation.",
            "- **Git-OID content-hash cache (`content_hash_cache.py`)**: `cache_path_for(wiki_root)` resolves the pinned derived-state path under `.brain-79/.cache/`, `load_entries(wiki_root)` returns valid oid-to-digest entries discarding corrupt data, and `store_entries(wiki_root, entries)` persists the v1 format atomically; clean files skip re-reads by oid, dirty paths bypass the cache, and `drift.lock` stays byte-identical with or without it.",
            "- **Prefix-bucket workspace index (`WorkspaceIndex`)**: `WorkspaceIndex(project_root, wiki_root, all_paths, known_dirs, known_wiki_prefixes, ...)` restricts `applies_to` glob candidates to directory-prefix buckets before pattern matching, so per-file matching cost follows candidate buckets rather than the full workspace file set.",
        ],
    }
    c40_extended_lines: dict[str, list[tuple[str, str]]] = {
        "features/transitive-drift-and-ripple-guards.md": [
            (
            "  - **Guard C (`core/ast_guards/`)**: `orchestrator.py` and `python_inspector.py` delegate baseline commit lookup to shared `resolve_article_baseline_commit()` with two-pass bounded first-parent history (`%P` parent resolution, migration-commit skipping, and article-only Pass 2 fallback). Guard C presence is enforced on both paths: `verified_articles` passes when the on-disk body already documents every added or changed rendering (removed-only changes still block), and writes/edits must document each required rendering in the new body (`guard_c_signature_missing` under strict enforcement, downgraded warning otherwise); articles named in both `writes`/`edits` and `verified_articles` follow the writes path only.",
            "  - **Guard C (`core/ast_guards/`)**: `orchestrator.py` and `python_inspector.py` delegate baseline commit lookup to shared `resolve_article_baseline_commit()` with two-pass bounded first-parent history (`%P` parent resolution, migration-commit skipping, and article-only Pass 2 fallback).",
            ),
            (
                "# Feature — Transitive drift detection, holistic ripple gates, anti-sprawl guards, and bounded governing context",
                "# Feature — Transitive drift detection, holistic ripple gates, anti-sprawl guards, and unbounded governing context",
            ),
            (
                "The Transitive Drift Detection and Ripple Guard subsystem prevents documentation decay, append-only drift, and wiki sprawl across evolving software codebases. It persists deterministic Merkle leaf-target state inside a Git-tracked `.brain-79/drift.lock` lockfile (`version: \"2.0\"`) while keeping Markdown frontmatter hash-free, and enforces four behavioral gates: the Hard Session Ripple Gate, the Anti-Sprawl Target Guard, bounded Signal 1 context orientation, and AST public API signature verification.",
                "The Transitive Drift Detection and Ripple Guard subsystem prevents documentation decay, append-only drift, and wiki sprawl across evolving software codebases. It persists deterministic Merkle leaf-target state inside a Git-tracked `.brain-79/drift.lock` lockfile (`version: \"2.0\"`) while keeping Markdown frontmatter hash-free, and enforces four behavioral gates: the Hard Session Ripple Gate, the Anti-Sprawl Target Guard, unbounded Signal 1 context orientation, and AST public API signature verification.",
            ),
            (
                "### 5. Bounded Signal 1 context & working-tree auto-binding (`orient.py`, `context.py`)",
                "### 5. Unbounded Signal 1 context & working-tree auto-binding (`orient.py`, `context.py`)",
            ),
            (
                "- **Hard caps**: `rank_context_articles()` returns at most the effective cap in total (`top_n` if positive, else 4; `get_context` defaults to 3 and `orient` to 4), ordered by score descending then path ascending, with weighted expansions counting inside the same cap (ADR-027).",
                "- **Unbounded Signal 1**: `rank_context_articles()` preserves 100% of direct `applies_to` matches without `top_n=4` truncation.",
            ),
            (
                "- **Exact orient budget**: `orient()` accounts the exact newline-joined length of index, schema, drift alerts, inlined blocks, ranked-prefix manifest entries shed from the end with a `+<k> more governing articles in INDEX.md` overflow line, the foundational anchor, and the exact-set unread tail against `MAX_ORIENT_INLINE_CHARS` (`64_000` chars).",
                "- **Mandatory reading manifest**: surfaces excess governing articles when inlined content plus reserved manifest/unread tail exceeds `MAX_ORIENT_INLINE_CHARS` (`64_000` chars / `16_000` tokens).",
            ),
            ("version: 0.23.0", "version: 0.20.0"),
        ],
        "features/cross-platform-and-lock-isolation.md": [
            (
                "- **Bounded FIFO cache (`BoundedFifoDict(max_entries)`)**: fifo-evicting dict capped at a maximum entry count (inserting past the cap evicts the oldest-inserted key; re-inserting updates in place), backing the bounded Git session, file-hash, and schema caches.",
                "- **Bounded FIFO cache (`BoundedFifoDict`)**: fifo-evicting dict capped at a maximum entry count (inserting past the cap evicts the oldest-inserted key; re-inserting updates in place), backing the bounded Git session, file-hash, and schema caches.",
            ),
            ("version: 0.23.0", "version: 0.18.0"),
        ],
        "decisions/adr-001-hybrid-cli.md": [
            (
                "Accepted. Only the clauses enumerated in ADR-020 are superseded as mapped there, and every other clause stands.",
                "Accepted",
            ),
        ],
        "decisions/adr-008-pure-index-routing-table.md": [
            (
                "Accepted. Only the clauses enumerated in ADR-024 are superseded as mapped there, and every other clause stands.",
                "Accepted",
            ),
        ],
        "decisions/adr-012-structural-quality-and-drift-detection.md": [
            (
                "Accepted. Only the clauses enumerated in ADR-023 are superseded as mapped there, and every other clause stands.",
                "Accepted",
            ),
        ],
        "decisions/adr-013-versioning-and-release-governance.md": [
            (
                "Accepted. Only the clauses enumerated in ADR-017 are superseded as mapped there, and every other clause stands.",
                "Accepted",
            ),
        ],
    }
    repo_root = Path(__file__).resolve().parents[1]
    for rel, base_text in base_articles.items():
        if not _bullet_colon_changed_lines(base_text):
            continue
        expected_lines = _strip_for_synthesis(normalize_bullet_colons(base_text)).splitlines()
        show_res = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"{CANDIDATE_SHA}:.brain-79/{rel}"],
            capture_output=True, text=True,
        )
        assert show_res.returncode == 0, f"candidate {CANDIDATE_SHA} has no .brain-79/{rel}: {show_res.stderr}"
        candidate_text = show_res.stdout
        actual_lines = _strip_for_synthesis(candidate_text).splitlines()
        for added_line in c40_added_lines.get(rel, []):
            assert added_line in actual_lines, rel
            actual_lines.remove(added_line)
        for candidate_line, expected_line in c40_extended_lines.get(rel, []):
            assert candidate_line in actual_lines, rel
            actual_lines[actual_lines.index(candidate_line)] = expected_line
        assert actual_lines == expected_lines, rel


def _confinement_violations(repo_root: Path, base_sha: str, candidate_sha: str | None = None) -> tuple[list[str], list[str]]:
    """Return (disallowed, protected) paths for the diff vs base, renames split (F-1)."""
    import re as _re

    endpoints = [base_sha] if candidate_sha is None else [base_sha, candidate_sha]
    changed_res = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--no-renames", "--name-only", *endpoints],
        capture_output=True, text=True, check=True,
    )
    changed = [p for p in changed_res.stdout.splitlines() if p]
    allowlist = _re.compile(
        r"^src/brain79/core/(validation|frontmatter|lint|lint_organizational|doctor|init_project|migration|session_commit|stats)\.py$"
        r"|^src/brain79/core/ast_guards/(python_inspector|orchestrator|treesitter_inspector)\.py$"
        r"|^src/brain79/core/(context|orient)\.py$"
        r"|^src/brain79/server\.py$"
        r"|^src/brain79/templates/SCHEMA\.md$"
        r"|^src/brain79/cli/dispatch\.py$"
        r"|^src/brain79/__main__\.py$"
        r"|^tests/test_product_governance_mechanisms\.py$"
        r"|^tests/test_bounded_retrieval\.py$"
        r"|^tests/(test_context|test_phase2_adversarial|test_transitive_drift_and_ripple|test_phase19_hierarchical_index)\.py$"
        r"|^tests/(test_session_triage_and_handoff_ergonomics|test_phase15_stats|test_project_upgrade_and_doctor|test_phase2_orient_and_graph|test_phase21_product_umbrella|test_cli)\.py$"
        r"|^tests/test_phase22_fts5_index\.py$"
        r"|^tests/test_phase22_perf_budgets\.py$"
        r"|^scripts/run_battle_gauntlet\.py$"
        r"|^benchmarks/scale/anchor/repo/\.brain-79/.*$"
        r"|^specs/2026-12-product-governance-mechanisms\.md$"
        r"|^specs/evidence/2026-12-product-governance-mechanisms/.*$"
        r"|^specs/2026-12-bounded-retrieval\.md$"
        r"|^specs/evidence/2026-12-bounded-retrieval/.*$"
        r"|^ARCHITECTURE\.md$"
        r"|^USER_GUIDE\.md$"
        r"|^llms\.txt$"
        r"|^CHANGELOG\.md$"
        r"|^tests/test_content_synchronization\.py$"
        r"|^tests/test_version_governance\.py$"
        r"|^tests/test_phase11_release_docs\.py$"
        r"|^tests/test_handoff_removal\.py$"
        r"|^tests/test_distillation_scar_lint\.py$"
        r"|^specs/2026-12-content-synchronization\.md$"
        r"|^specs/evidence/2026-12-content-synchronization/.*$"
        r"|^smoke\.sh$"
        r"|^\.brain-79/.*$"
    )
    disallowed = [p for p in changed if not allowlist.search(p)]

    protected_res = subprocess.run(
        [
            "git", "-C", str(repo_root), "diff", "--no-renames", "--name-only", *endpoints, "--",
            "specs/2026-12-opencode-mcp-harness.md",
            "specs/TEMPLATE.md",
            "specs",
            ":(exclude)specs/2026-12-product-governance-mechanisms.md",
            ":(exclude)specs/evidence/2026-12-product-governance-mechanisms",
            ":(exclude)specs/2026-12-bounded-retrieval.md",
            ":(exclude)specs/evidence/2026-12-bounded-retrieval",
            ":(exclude)specs/2026-12-content-synchronization.md",
            ":(exclude)specs/evidence/2026-12-content-synchronization",
            "specs/archive",
            "pyproject.toml",
            "src/brain79/templates/SCHEMA_GENERAL.md",
        ],
        capture_output=True, text=True, check=True,
    )
    protected = [p for p in protected_res.stdout.splitlines() if p]
    return disallowed, protected


def test_candidate_diff_confinement() -> None:
    """C-42/C-44: candidate diff vs base stays inside the allowlist; protected diff is empty.

    Confinement is re-anchored to the E5 stage base (C-27 above); the frozen
    colon-migration synthesis tests keep measuring against BASE_SHA.
    """
    repo_root = Path(__file__).resolve().parents[1]
    probe = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", f"{E5_BASE_SHA}^{{commit}}", f"{CANDIDATE_SHA}^{{commit}}"],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        pytest.skip(f"base {E5_BASE_SHA} or candidate {CANDIDATE_SHA} unresolvable")
    disallowed, protected = _confinement_violations(repo_root, E5_BASE_SHA, CANDIDATE_SHA)
    assert disallowed == [], f"paths outside the C-42 allowlist: {disallowed}"
    assert protected == [], f"protected surfaces changed: {protected}"


def test_candidate_diff_confinement_detects_rename_from_protected(tmp_path: Path) -> None:
    """F-1 regression: renaming a protected path into an allowlisted path is detected."""
    repo = tmp_path / "scratch"
    (repo / "specs").mkdir(parents=True)
    (repo / "src" / "brain79" / "core").mkdir(parents=True)
    (repo / "specs" / "TEMPLATE.md").write_text("protected template\n", encoding="utf-8", newline="\n")
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")
    base_sha = _git(repo, "rev-parse", "HEAD")
    _git(repo, "mv", "specs/TEMPLATE.md", "src/brain79/core/doctor.py")

    disallowed, protected = _confinement_violations(repo, base_sha)
    assert "specs/TEMPLATE.md" in disallowed
    assert "specs/TEMPLATE.md" in protected
    assert "src/brain79/core/doctor.py" not in disallowed


def test_doctor_protocol_sync_ok_on_repository() -> None:
    from brain79.core.doctor import run_doctor

    repo_root = Path(__file__).resolve().parents[1]
    report = run_doctor(project_root=repo_root, wiki_root=repo_root / ".brain-79")
    check = next(c for c in report.checks if c.category == "protocol_sync")
    assert check.status == "ok"
