"""Stage 1 tests for SPEC-202612-wiki-commit-sync: pre-commit hook v2.

Real-interface tests: each project is built with `brain79 init` + `brain79
write` in a temp git repo, the installed `.git/hooks/pre-commit` is executed
directly, and assertions use stable substrings from C-4/C-14/C-16 (no snapshots).
"""

import ast
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import stat
import subprocess
import sys

import pytest

from brain79.core.doctor import DoctorCheck, run_doctor
from brain79.core.frontmatter import clear_schema_cache, load_active_schema
from brain79.core.init_project import PRE_COMMIT_HOOK_SCRIPT, sync_git_hooks
from conftest import strip_seeded_foundational_articles

CHECKLIST_LINES = [
    "- Features added, modified, or removed?",
    "- Architecture changes?",
    "- ADR-worthy decisions?",
    "- Product overview (product/overview) update?",
    "- Changelog entry?",
]
BYPASS_LINE = "Skip only this check: BRAIN79_SKIP_WIKI_CHECK=1 git commit"
NO_VERIFY_LINE = "Bypass all hooks: git commit --no-verify"


def _bin_dir() -> Path:
    candidate = Path(sys.executable).resolve().parent
    if (candidate / "brain79").exists():
        return candidate
    found = shutil.which("brain79")
    assert found is not None, "brain79 binary not found"
    return Path(found).resolve().parent


def _env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = f"{_bin_dir()}{os.pathsep}{env.get('PATH', '')}"
    env.pop("BRAIN79_SKIP_WIKI_CHECK", None)
    if extra:
        env.update(extra)
    return env


def _run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, env=env or _env(), capture_output=True, text=True)


def _git(proj: Path, *args: str) -> subprocess.CompletedProcess[str]:
    res = _run(["git", *args], proj)
    assert res.returncode == 0, f"git {args} failed: {res.stdout}{res.stderr}"
    return res


def _brain79(proj: Path, *args: str) -> subprocess.CompletedProcess[str]:
    res = _run([str(_bin_dir() / "brain79"), *args], proj)
    assert res.returncode == 0, f"brain79 {args} failed: {res.stdout}{res.stderr}"
    return res


def _article(summary: str, applies_to: str, heading: str) -> str:
    return (
        "---\n"
        "type: feature\n"
        f"summary: {summary}\n"
        "status: shipped\n"
        "version: 1.0.0\n"
        "applies_to:\n"
        f'  - "{applies_to}"\n'
        "last_updated: 2026-12-26\n"
        "---\n\n"
        f"# {heading}\n\n## Overview\n\n{summary}.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _write_article(proj: Path, rel: str, content: str) -> None:
    scratch = proj.parent / f"article-{rel.replace('/', '-')}"
    scratch.write_text(content, encoding="utf-8", newline="\n")
    try:
        _brain79(proj, "write", rel, "--content-file", str(scratch))
    finally:
        scratch.unlink(missing_ok=True)


def _rewrite_enforcement(proj: Path, *raw_lines: str) -> None:
    """Replace every frontmatter `enforcement:` line with the given raw lines."""
    schema = proj / ".brain-79" / "SCHEMA.md"
    lines = schema.read_text(encoding="utf-8").splitlines()
    closing = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), len(lines))
    kept = [ln for ln in lines[:closing] if not ln.startswith("enforcement:")]
    new_lines = kept + list(raw_lines) + lines[closing:]
    schema.write_text("\n".join(new_lines) + "\n", encoding="utf-8", newline="\n")


def _write_schema_fm(proj: Path, fm_lines: list[str]) -> None:
    schema = proj / ".brain-79" / "SCHEMA.md"
    schema.write_text("---\n" + "\n".join(fm_lines) + "\n---\n\n# Schema\n", encoding="utf-8", newline="\n")


def _loader_enforcement(proj: Path) -> str:
    """Authoritative verdict: real load_active_schema, strict when it raises."""
    clear_schema_cache()
    try:
        return load_active_schema(proj / ".brain-79").enforcement
    except Exception:
        return "strict"


def _set_enforcement(proj: Path, value_line: str) -> None:
    schema = proj / ".brain-79" / "SCHEMA.md"
    text = schema.read_text(encoding="utf-8")
    assert "enforcement: strict" in text
    schema.write_text(text.replace("enforcement: strict", f"enforcement: {value_line}", 1), encoding="utf-8", newline="\n")


def _make_project(tmp_path: Path, *, unicode_governed: bool = False, proj_name: str = "proj") -> Path:
    proj = tmp_path / proj_name
    proj.mkdir(parents=True)
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "config", "user.email", "hook@example.com")
    _git(proj, "config", "user.name", "Hook Test")
    (proj / "src").mkdir()
    (proj / "src" / "auth.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
    (proj / "src" / "other.py").write_text("y = 1\n", encoding="utf-8", newline="\n")
    if unicode_governed:
        (proj / "src" / "café.py").write_text("z = 1\n", encoding="utf-8", newline="\n")
    _brain79(proj, "init")
    # Remove init-seeded umbrella articles so lint direction passes on a
    # clean baseline (same fixture pattern as tests/test_git_hook.py).
    strip_seeded_foundational_articles(proj / ".brain-79")
    hook = proj / ".git" / "hooks" / "pre-commit"
    assert hook.exists(), "brain79 init must install the pre-commit hook"
    _write_article(proj, "features/auth.md", _article("auth module governance", "src/auth.py", "Auth"))
    if unicode_governed:
        _write_article(proj, "features/uni.md", _article("unicode module governance", "src/café.py", "Uni"))
    _git(proj, "add", "-A")
    _git(proj, "commit", "-q", "--no-verify", "-m", "baseline")
    return proj


def _hook_cmd(hook: Path) -> list[str]:
    if sys.platform == "win32":
        sh = shutil.which("sh")
        if sh is None:
            pytest.skip("Requires POSIX sh to run the pre-commit hook on Windows")
        return [sh, str(hook)]
    return [str(hook)]


def _run_hook(proj: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    hook = proj / ".git" / "hooks" / "pre-commit"
    return _run(_hook_cmd(hook), proj, env=_env(extra_env))


def _stage_auth_modified(proj: Path) -> None:
    (proj / "src" / "auth.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "src/auth.py")


def _put_blob_in_index(proj: Path, blob: bytes, mode: str, path: str) -> None:
    res = subprocess.run(
        ["git", "hash-object", "-w", "--stdin"], cwd=proj, env=_env(),
        input=blob, capture_output=True,
    )
    assert res.returncode == 0, res.stderr
    oid = res.stdout.decode().strip()
    _git(proj, "update-index", "--cacheinfo", f"{mode},{oid},{path}")


def _put_lock_blob_in_index(proj: Path, blob: bytes) -> None:
    _put_blob_in_index(proj, blob, "100644", ".brain-79/drift.lock")


def test_existing_lint_direction_runs_first(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    # Failing lint: invalid wiki article staged alongside governed drift.
    _stage_auth_modified(proj)
    (proj / ".brain-79" / "topics").mkdir(exist_ok=True)
    (proj / ".brain-79" / "topics" / "bad.md").write_text("# No frontmatter\n", encoding="utf-8")
    _git(proj, "add", ".brain-79/topics/bad.md")
    res = _run_hook(proj)
    combined = res.stdout + res.stderr
    assert res.returncode != 0
    assert "wiki sync check: block" not in combined and "wiki sync check: warn" not in combined
    assert "stale article:" not in combined

    # Passing lint: refresh the governing article via brain79 write, stage
    # wiki + governed change together; lint passes and no stale check fires.
    proj2 = _make_project(tmp_path / "second")
    (proj2 / "src" / "auth.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    _write_article(
        proj2, "features/auth.md",
        _article("auth module governance revised", "src/auth.py", "Auth"),
    )
    _git(proj2, "add", "-A")
    res2 = _run_hook(proj2)
    assert res2.returncode == 0, res2.stdout + res2.stderr
    assert "stale article:" not in res2.stderr


def test_stale_set_covers_modified_deleted_and_unicode_governed_paths(tmp_path: Path) -> None:
    proj = _make_project(tmp_path, unicode_governed=True)
    (proj / "src" / "auth.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "src/auth.py")
    (proj / "src" / "café.py").unlink()
    _git(proj, "add", "-A", "--", "src/café.py")
    res = _run_hook(proj)
    assert res.returncode == 1
    assert "stale article: features/auth.md triggered by: src/auth.py" in res.stderr
    assert "stale article: features/uni.md triggered by: src/café.py" in res.stderr
    # Sorted by article_path in code point order.
    assert res.stderr.index("features/auth.md") < res.stderr.index("features/uni.md")

    # Mode-120000 symlink blob whose target embeds a NUL byte: resolution
    # fails, digest is uncomputable, and the path counts as stale (no
    # traceback) in both strict and balanced modes.
    proj2 = _make_project(tmp_path / "symlink")
    (proj2 / "src" / "real.py").write_text("r = 1\n", encoding="utf-8", newline="\n")
    (proj2 / "src" / "auth.py").unlink()
    (proj2 / "src" / "auth.py").symlink_to("real.py")
    _git(proj2, "add", "src/auth.py", "src/real.py")
    _put_blob_in_index(proj2, b"target.py\x00junk", "120000", "src/auth.py")
    strict = _run_hook(proj2)
    assert strict.returncode == 1
    assert strict.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in strict.stderr
    assert "Traceback" not in strict.stdout + strict.stderr
    _set_enforcement(proj2, "balanced")
    balanced = _run_hook(proj2)
    assert balanced.returncode == 0
    assert balanced.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "stale article: features/auth.md triggered by: src/auth.py" in balanced.stderr
    assert "Traceback" not in balanced.stdout + balanced.stderr


def test_strict_mode_blocks_and_non_strict_warns(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)

    strict = _run_hook(proj)
    assert strict.returncode == 1
    assert strict.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert NO_VERIFY_LINE in strict.stderr

    _set_enforcement(proj, "balanced")
    balanced = _run_hook(proj)
    assert balanced.returncode == 0
    assert balanced.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "--no-verify" not in balanced.stderr

    # Quoted value still parses as balanced (schema-loading semantics).
    schema = proj / ".brain-79" / "SCHEMA.md"
    schema.write_text(
        schema.read_text(encoding="utf-8").replace("enforcement: balanced", 'enforcement: "balanced"', 1),
        encoding="utf-8", newline="\n",
    )
    quoted = _run_hook(proj)
    assert quoted.returncode == 0
    assert quoted.stderr.splitlines()[0] == "brain79 wiki sync check: warn"

    # Invalid value defaults to strict and blocks.
    schema.write_text(
        schema.read_text(encoding="utf-8").replace('enforcement: "balanced"', "enforcement: banana", 1),
        encoding="utf-8", newline="\n",
    )
    invalid = _run_hook(proj)
    assert invalid.returncode == 1
    assert invalid.stderr.splitlines()[0] == "brain79 wiki sync check: block"

    # Advisory warns (single-quoted value accepted too).
    schema.write_text(
        schema.read_text(encoding="utf-8").replace("enforcement: banana", "enforcement: 'advisory'", 1),
        encoding="utf-8", newline="\n",
    )
    advisory = _run_hook(proj)
    assert advisory.returncode == 0
    assert advisory.stderr.splitlines()[0] == "brain79 wiki sync check: warn"

    # Loader-mirror cases (fix-s1-c1 F-1): verdicts probed from
    # brain79.core.frontmatter.load_active_schema.
    # Inline YAML comment is stripped by the loader -> balanced warns.
    _rewrite_enforcement(proj, "enforcement: balanced # warn only")
    inline_comment = _run_hook(proj)
    assert inline_comment.returncode == 0
    assert inline_comment.stderr.splitlines()[0] == "brain79 wiki sync check: warn"

    # Uppercase value is lowercased by the loader -> balanced warns.
    _rewrite_enforcement(proj, "enforcement: BALANCED")
    uppercase = _run_hook(proj)
    assert uppercase.returncode == 0
    assert uppercase.stderr.splitlines()[0] == "brain79 wiki sync check: warn"

    # Duplicate enforcement keys make the loader raise -> default strict.
    _rewrite_enforcement(proj, "enforcement: balanced", "enforcement: balanced")
    duplicate = _run_hook(proj)
    assert duplicate.returncode == 1
    assert duplicate.stderr.splitlines()[0] == "brain79 wiki sync check: block"

    # Malformed closing delimiter (trailing space): loader raises -> strict.
    _rewrite_enforcement(proj, "enforcement: balanced")
    schema.write_text(
        schema.read_text(encoding="utf-8").replace("\n---\n", "\n--- \n", 1),
        encoding="utf-8", newline="\n",
    )
    malformed = _run_hook(proj)
    assert malformed.returncode == 1
    assert malformed.stderr.splitlines()[0] == "brain79 wiki sync check: block"

    # BOM and CRLF are normalized by the loader -> balanced still warns.
    schema.write_text(
        schema.read_text(encoding="utf-8").replace("\n--- \n", "\n---\n", 1),
        encoding="utf-8", newline="\n",
    )
    _rewrite_enforcement(proj, "enforcement: balanced")
    schema = proj / ".brain-79" / "SCHEMA.md"
    bom_crlf = schema.read_text(encoding="utf-8").replace("\n", "\r\n")
    schema.write_bytes(b"\xef\xbb\xbf" + bom_crlf.encode("utf-8"))
    normalized = _run_hook(proj)
    assert normalized.returncode == 0
    assert normalized.stderr.splitlines()[0] == "brain79 wiki sync check: warn"

    # Loader-identical battery (fix-s1-c2 F-4/F-5): expected verdicts are
    # derived in-test from the real load_active_schema on the same SCHEMA
    # fixture; the hook subprocess must match block/warn exactly.
    battery: list[tuple[str, list[str]]] = [
        ("nested-block-dup", ["type: schema", "enforcement: balanced", "meta:", "  a: 1", "  a: 2"]),
        ("flow-dup", ["type: schema", "enforcement: balanced", "meta: {a: 1, a: 2}"]),
        ("list-flow-dup", ["type: schema", "enforcement: balanced", "items:", "  - {a: 1, a: 2}"]),
        ("unknown-block-dup", ["type: schema", "enforcement: balanced", "unknown_block:", "  x: 1", "  x: 2"]),
        ("block-scalar-folded", ["type: schema", "enforcement: >", "  balanced"]),
        ("block-scalar-literal", ["type: schema", "enforcement: |", "  balanced"]),
        ("plain-multiline", ["type: schema", "enforcement: balan", "  ced"]),
        ("anchor-value", ["type: schema", "enforcement: &e balanced"]),
        ("alias-value", ["type: schema", "x_anchor: &e balanced", "enforcement: *e"]),
        ("dq-escape-x62", ["type: schema", r'enforcement: "\x62alanced"']),
        ("dq-escape-u", ["type: schema", r'enforcement: "balanc\u0065d"']),
        ("indented-root", ["  type: schema", "  enforcement: balanced"]),
        ("sv-hex", ["type: schema", "schema_version: 0x4", "enforcement: balanced"]),
        ("sv-underscore", ["type: schema", "schema_version: 4_0", "enforcement: balanced"]),
        ("int-key", ["type: schema", "4: thing", "enforcement: balanced"]),
        ("bool-key", ["type: schema", "true: thing", "enforcement: balanced"]),
    ]
    for label, fm_lines in battery:
        _write_schema_fm(proj, fm_lines)
        expected = _loader_enforcement(proj)
        res = _run_hook(proj)
        exp_word = "block" if expected == "strict" else "warn"
        exp_rc = 1 if expected == "strict" else 0
        assert res.returncode == exp_rc, f"{label}: loader={expected} hook rc={res.returncode} err={res.stderr!r}"
        assert res.stderr.splitlines()[0] == f"brain79 wiki sync check: {exp_word}", label
        assert "Traceback" not in res.stdout + res.stderr, label

    # F-6 (fix-s1-c3): hook python3 cannot import yaml (shim python3 with a
    # yaml import blocker), but brain79 on PATH is a shim whose shebang
    # targets the PyYAML-capable test interpreter. Delegation through
    # brain79's own interpreter must still resolve the real verdicts.
    shim_dir = tmp_path / "shimbin"
    shim_dir.mkdir()
    real_brain79 = _bin_dir() / "brain79"
    (shim_dir / "brain79").write_text(
        f"#!{sys.executable}\n"
        "import runpy, sys\n"
        f"sys.argv[0] = {str(real_brain79)!r}\n"
        f"runpy.run_path({str(real_brain79)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    (shim_dir / "brain79").chmod(0o755)
    (shim_dir / "python3").write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "class _Blocker:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'yaml' or name.startswith('yaml.'):\n"
        "            raise ModuleNotFoundError('yaml blocked in shim python3')\n"
        "        return None\n"
        "sys.meta_path.insert(0, _Blocker())\n"
        "_code = sys.stdin.read() if len(sys.argv) > 1 and sys.argv[1] == '-' else ''\n"
        "exec(compile(_code, '<hook>', 'exec'), {'__name__': '__main__'})\n",
        encoding="utf-8",
    )
    (shim_dir / "python3").chmod(0o755)
    shim_env = _env()
    shim_env["PATH"] = f"{shim_dir}{os.pathsep}{shim_env['PATH']}"

    def _run_hook_shimmed() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            _hook_cmd(proj / ".git" / "hooks" / "pre-commit"),
            cwd=proj, env=shim_env, capture_output=True, text=True,
        )

    _write_schema_fm(proj, ["type: schema", "enforcement: balanced"])
    assert _loader_enforcement(proj) == "balanced"
    shimmed_balanced = _run_hook_shimmed()
    assert shimmed_balanced.returncode == 0, shimmed_balanced.stderr
    assert shimmed_balanced.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "Traceback" not in shimmed_balanced.stdout + shimmed_balanced.stderr

    _write_schema_fm(proj, ["type: schema", "enforcement: strict"])
    assert _loader_enforcement(proj) == "strict"
    shimmed_strict = _run_hook_shimmed()
    assert shimmed_strict.returncode == 1
    assert shimmed_strict.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "Traceback" not in shimmed_strict.stdout + shimmed_strict.stderr


def test_message_lists_stale_articles_checklist_and_bypass_lines(tmp_path: Path) -> None:
    proj = _make_project(tmp_path, unicode_governed=True)
    (proj / "src" / "auth.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    (proj / "src" / "café.py").write_text("z = 2\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "-A")
    res = _run_hook(proj)
    assert res.returncode == 1
    lines = res.stderr.splitlines()
    assert lines[0] == "brain79 wiki sync check: block"
    assert lines[1] == "stale article: features/auth.md triggered by: src/auth.py"
    assert lines[2] == "stale article: features/uni.md triggered by: src/café.py"
    assert lines[3:8] == CHECKLIST_LINES
    assert lines[8] == BYPASS_LINE
    assert lines[9] == NO_VERIFY_LINE
    assert "git commit --force" not in res.stderr


    # F-7 (fix-s1-c3): malformed custom_types makes the real loader raise
    # TypeError, so C-3 defaults to strict and the hook must block.
    for label, fm_lines in [
        ("custom-types-required-int", ["type: schema", "enforcement: balanced", "custom_types:", "  auth:", "    required: 5"]),
        ("custom-types-directory-list", ["type: schema", "enforcement: balanced", "custom_types:", "  auth:", "    directory: [a, b]"]),
    ]:
        _write_schema_fm(proj, fm_lines)
        assert _loader_enforcement(proj) == "strict", label
        res = _run_hook(proj)
        assert res.returncode == 1, label
        assert res.stderr.splitlines()[0] == "brain79 wiki sync check: block", label
        assert "Traceback" not in res.stdout + res.stderr, label


def test_env_bypass_skips_only_new_check(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    skipped = _run_hook(proj, {"BRAIN79_SKIP_WIKI_CHECK": "1"})
    assert skipped.returncode == 0
    assert skipped.stdout == "" and skipped.stderr == ""

    not_skipped = _run_hook(proj, {"BRAIN79_SKIP_WIKI_CHECK": "0"})
    assert not_skipped.returncode == 1
    assert "stale article:" in not_skipped.stderr

    # Env bypass must not swallow a C-1 lint failure.
    (proj / ".brain-79" / "topics").mkdir(exist_ok=True)
    (proj / ".brain-79" / "topics" / "bad.md").write_text("# No frontmatter\n", encoding="utf-8")
    _git(proj, "add", ".brain-79/topics/bad.md")
    lint_fail = _run_hook(proj, {"BRAIN79_SKIP_WIKI_CHECK": "1"})
    assert lint_fail.returncode != 0
    assert "stale article:" not in lint_fail.stderr


def test_pure_addition_absent_from_drift_lock_is_not_reported(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    (proj / "src" / "brand_new.py").write_text("n = 1\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "src/brand_new.py")
    res = _run_hook(proj)
    assert res.returncode == 0
    assert res.stdout == "" and res.stderr == ""


def test_hook_check_leaves_worktree_index_and_drift_lock_unchanged(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)

    def snapshot() -> tuple[dict[str, bytes], str, str]:
        files = {
            str(p.relative_to(proj)): p.read_bytes()
            for p in sorted(proj.rglob("*"))
            if p.is_file() and ".git" not in p.parts
        }
        index = _git(proj, "ls-files", "-s").stdout
        lock = (proj / ".brain-79" / "drift.lock").read_bytes()
        assert hashlib.sha256(lock).hexdigest() == expected_lock_digest
        return files, index, lock.decode("utf-8")

    expected_lock_digest = hashlib.sha256(
        (proj / ".brain-79" / "drift.lock").read_bytes()
    ).hexdigest()
    before = snapshot()
    res = _run_hook(proj)
    assert res.returncode == 1
    assert snapshot() == before


def test_noop_without_lock_targets_or_stale_set(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)

    # (a) Index lock absent (worktree lock ignored) -> silent no-op.
    _git(proj, "rm", "-q", "--cached", ".brain-79/drift.lock")
    res = _run_hook(proj)
    assert res.returncode == 0 and res.stdout == "" and res.stderr == ""

    # (b) No staged path matches a drift.lock targets key -> silent no-op.
    proj2 = _make_project(tmp_path / "second")
    (proj2 / "src" / "other.py").write_text("y = 2\n", encoding="utf-8", newline="\n")
    _git(proj2, "add", "src/other.py")
    res2 = _run_hook(proj2)
    assert res2.returncode == 0 and res2.stdout == "" and res2.stderr == ""

    # (c) Stale set empty: CRLF-only change normalizes to the recorded digest.
    proj3 = _make_project(tmp_path / "third")
    (proj3 / "src" / "auth.py").write_bytes(b"x = 1\r\n")
    _git(proj3, "add", "src/auth.py")
    res3 = _run_hook(proj3)
    assert res3.returncode == 0 and res3.stdout == "" and res3.stderr == ""


def test_hook_template_shebang_v2_marker_and_literal_anchors() -> None:
    lines = PRE_COMMIT_HOOK_SCRIPT.splitlines()
    assert lines[0] == "#!/usr/bin/env bash"
    assert lines[1] == "# brain-79 pre-commit hook v2"
    assert "set -e" in lines
    path_line = 'export PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$XDG_BIN_HOME:$USERPROFILE/.local/bin"'
    assert path_line in PRE_COMMIT_HOOK_SCRIPT
    assert "lint --strict" in PRE_COMMIT_HOOK_SCRIPT
    assert r"^\.brain-79/(.*\.md|drift\.lock)$" in PRE_COMMIT_HOOK_SCRIPT


def test_malformed_or_unreadable_lock_fails_closed_per_enforcement_profile(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    valid_digest = "sha256:" + "0" * 16
    # Refresh worktree article+lock for the staged auth change via
    # brain79 write so the C-1 lint branch (triggered by the staged index
    # lock) passes; the stale check then reads only the malformed index
    # blob put there below. The refreshed wiki files stay unstaged.
    _write_article(proj, "features/auth.md", _article("auth module governance revised", "src/auth.py", "Auth"))

    # Malformed JSON in the index lock: strict fails closed with lock-error only.
    _put_lock_blob_in_index(proj, b"{not json\n")
    strict = _run_hook(proj)
    assert strict.returncode == 1
    assert strict.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Balanced profile: lock-error line but commit proceeds.
    _set_enforcement(proj, "balanced")
    balanced = _run_hook(proj)
    assert balanced.returncode == 0
    assert balanced.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Env bypass is consulted before reading the lock: silent skip.
    skipped = _run_hook(proj, {"BRAIN79_SKIP_WIKI_CHECK": "1"})
    # C-1 lint still runs (staged lock) and reports on stdout; the new check
    # itself is skipped silently on stderr.
    assert skipped.returncode == 0 and skipped.stderr == ""
    assert "lock-error" not in skipped.stdout + skipped.stderr

    # Missing required top-level field ("articles") fails closed too.
    _put_lock_blob_in_index(proj, json.dumps({"version": "2.0"}).encode())
    missing = _run_hook(proj)
    assert missing.returncode == 0  # balanced
    assert missing.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # ASCII control character in an article key fails closed.
    control_lock = {
        "version": "2.0",
        "articles": {
            "features/au\x01th.md": {"digest": valid_digest, "count": 1, "targets": {"src/auth.py": valid_digest}},
        },
    }
    _put_lock_blob_in_index(proj, json.dumps(control_lock).encode())
    control = _run_hook(proj)
    assert control.returncode == 0  # balanced
    assert control.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Unreadable index lock cases (fix-s1-c1 F-3), balanced profile here.
    _put_lock_blob_in_index(proj, b"\xff\xfe{}")
    bad_utf8 = _run_hook(proj)
    assert bad_utf8.returncode == 0
    assert bad_utf8.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    _put_lock_blob_in_index(proj, b"x" * (10485760 + 1))
    oversized = _run_hook(proj)
    assert oversized.returncode == 0
    assert oversized.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    missing_oid = "1" * 40
    _git(proj, "update-index", "--cacheinfo", f"100644,{missing_oid},.brain-79/drift.lock")
    missing_obj = _run_hook(proj)
    assert missing_obj.returncode == 0
    assert missing_obj.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Advisory profile also proceeds (exit 0) with the lock-error line.
    _rewrite_enforcement(proj, "enforcement: advisory")
    advisory = _run_hook(proj)
    assert advisory.returncode == 0
    assert advisory.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Strict profile with invalid UTF-8 lock bytes blocks (exit 1).
    _rewrite_enforcement(proj, "enforcement: strict")
    _put_lock_blob_in_index(proj, b"\xff\xfe{}")
    strict_utf8 = _run_hook(proj)
    assert strict_utf8.returncode == 1
    assert strict_utf8.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]


# --- fix-s3-c2 (C-13 matrix completion): lock fields, modes, blobs, symlinks ---


def test_lock_missing_version_or_entry_fields_fails_closed(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    valid_digest = "sha256:" + "0" * 16
    # Refresh worktree article+lock so the C-1 lint branch passes; the stale
    # check then reads only the malformed index blob put below.
    _write_article(proj, "features/auth.md", _article("auth module governance revised", "src/auth.py", "Auth"))
    entry = {"digest": valid_digest, "count": 1, "targets": {"src/auth.py": valid_digest}}

    # Missing required top-level field ("version") fails closed in strict.
    _put_lock_blob_in_index(proj, json.dumps({"articles": {"features/auth.md": entry}}).encode())
    missing_version = _run_hook(proj)
    assert missing_version.returncode == 1
    assert missing_version.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]
    assert "Traceback" not in missing_version.stdout + missing_version.stderr

    # Each missing required entry field fails closed in strict.
    for missing_field in ("digest", "count", "targets"):
        bad_entry = {k: v for k, v in entry.items() if k != missing_field}
        _put_lock_blob_in_index(
            proj, json.dumps({"version": "2.0", "articles": {"features/auth.md": bad_entry}}).encode()
        )
        res = _run_hook(proj)
        assert res.returncode == 1, missing_field
        assert res.stderr.splitlines() == ["brain79 wiki sync check: lock-error"], missing_field
        assert "Traceback" not in res.stdout + res.stderr, missing_field

    # Balanced profile proceeds with the lock-error line only.
    _set_enforcement(proj, "balanced")
    _put_lock_blob_in_index(proj, json.dumps({"articles": {"features/auth.md": entry}}).encode())
    balanced = _run_hook(proj)
    assert balanced.returncode == 0
    assert balanced.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]


def test_lock_control_character_in_target_key_fails_closed(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    valid_digest = "sha256:" + "0" * 16
    _write_article(proj, "features/auth.md", _article("auth module governance revised", "src/auth.py", "Auth"))
    control_lock = {
        "version": "2.0",
        "articles": {
            "features/auth.md": {"digest": valid_digest, "count": 1, "targets": {"src/au\x01th.py": valid_digest}},
        },
    }
    _put_lock_blob_in_index(proj, json.dumps(control_lock).encode())
    strict = _run_hook(proj)
    assert strict.returncode == 1
    assert strict.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]
    assert "Traceback" not in strict.stdout + strict.stderr

    _set_enforcement(proj, "balanced")
    balanced = _run_hook(proj)
    assert balanced.returncode == 0
    assert balanced.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]
    assert "Traceback" not in balanced.stdout + balanced.stderr


def test_non_regular_index_modes_for_governed_paths_are_stale(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    head_oid = _git(proj, "rev-parse", "HEAD").stdout.strip()
    tree_oid = _git(proj, "write-tree").stdout.strip()

    # Gitlink (160000) staged entry: uncomputable digest counts as differing.
    _git(proj, "update-index", "--cacheinfo", f"160000,{head_oid},src/auth.py")
    gitlink = _run_hook(proj)
    assert gitlink.returncode == 1
    assert gitlink.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in gitlink.stderr
    assert "Traceback" not in gitlink.stdout + gitlink.stderr

    # Tree (040000) staged entry: same stale verdict, warn under balanced.
    _set_enforcement(proj, "balanced")
    _git(proj, "update-index", "--cacheinfo", f"040000,{tree_oid},src/auth.py")
    tree = _run_hook(proj)
    assert tree.returncode == 0
    # Git itself warns about the crafted tree index entry on stderr; the
    # hook verdict lines must still be present in order after it.
    assert "brain79 wiki sync check: warn" in tree.stderr.splitlines()
    assert "stale article: features/auth.md triggered by: src/auth.py" in tree.stderr
    assert "Traceback" not in tree.stdout + tree.stderr


def test_oversized_or_unreadable_governed_blob_is_stale(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)

    # Oversized staged blob (> 10485760 bytes): uncomputable -> stale, strict blocks.
    _put_blob_in_index(proj, b"x" * (10485760 + 1), "100644", "src/auth.py")
    oversized = _run_hook(proj)
    assert oversized.returncode == 1
    assert oversized.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in oversized.stderr
    assert "Traceback" not in oversized.stdout + oversized.stderr

    # Unreadable staged blob (missing object): uncomputable -> stale.
    _git(proj, "update-index", "--cacheinfo", "100644," + "1" * 40 + ",src/auth.py")
    unreadable = _run_hook(proj)
    assert unreadable.returncode == 1
    assert unreadable.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in unreadable.stderr
    assert "Traceback" not in unreadable.stdout + unreadable.stderr

    # Balanced profile warns and proceeds on the same unreadable blob.
    _set_enforcement(proj, "balanced")
    balanced = _run_hook(proj)
    assert balanced.returncode == 0
    assert balanced.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "stale article: features/auth.md triggered by: src/auth.py" in balanced.stderr


def test_symlink_resolution_failures_are_stale_and_match_is_not(tmp_path: Path) -> None:
    def _assert_stale_block(proj: Path) -> subprocess.CompletedProcess[str]:
        res = _run_hook(proj)
        assert res.returncode == 1, res.stdout + res.stderr
        assert res.stderr.splitlines()[0] == "brain79 wiki sync check: block"
        assert "stale article: features/auth.md triggered by: src/auth.py" in res.stderr
        assert "Traceback" not in res.stdout + res.stderr
        return res

    # Symlink loop in the worktree resolution chain: uncomputable -> stale.
    proj = _make_project(tmp_path / "loop")
    auth = proj / "src" / "auth.py"
    auth.unlink()
    auth.symlink_to("loop.py")
    (proj / "src" / "loop.py").symlink_to("auth.py")
    _put_blob_in_index(proj, b"loop.py", "120000", "src/auth.py")
    _assert_stale_block(proj)
    _set_enforcement(proj, "balanced")
    loop_warn = _run_hook(proj)
    assert loop_warn.returncode == 0
    assert loop_warn.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "stale article: features/auth.md triggered by: src/auth.py" in loop_warn.stderr
    assert "Traceback" not in loop_warn.stdout + loop_warn.stderr

    # Dangling resolved target: uncomputable -> stale.
    proj = _make_project(tmp_path / "dangling")
    _put_blob_in_index(proj, b"missing.py", "120000", "src/auth.py")
    _assert_stale_block(proj)

    # Escaping resolved target: the outside file EXISTS at the symlink's
    # actual resolved path (<tmp>/escaping/escaping-outside.py, one level
    # above the project root <tmp>/escaping/proj) with content whose digest
    # matches the recorded digest. Containment failure alone must stale.
    proj = _make_project(tmp_path / "escaping")
    outside = tmp_path / "escaping" / "escaping-outside.py"
    outside.write_text("x = 1\n", encoding="utf-8", newline="\n")
    assert outside.exists()
    _put_blob_in_index(proj, b"../../escaping-outside.py", "120000", "src/auth.py")
    _assert_stale_block(proj)
    _set_enforcement(proj, "balanced")
    escape_warn = _run_hook(proj)
    assert escape_warn.returncode == 0
    assert escape_warn.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "stale article: features/auth.md triggered by: src/auth.py" in escape_warn.stderr
    assert "Traceback" not in escape_warn.stdout + escape_warn.stderr

    # Escaping resolved target with a divergent digest: also stale.
    proj = _make_project(tmp_path / "escaping-divergent")
    outside = tmp_path / "escaping-divergent" / "escaping-outside.py"
    outside.write_text("x = 99\n", encoding="utf-8", newline="\n")
    assert outside.exists()
    _put_blob_in_index(proj, b"../../escaping-outside.py", "120000", "src/auth.py")
    _assert_stale_block(proj)

    # Oversized resolved target: uncomputable -> stale.
    proj = _make_project(tmp_path / "oversized")
    (proj / "src" / "real.py").write_bytes(b"x" * (10485760 + 1))
    _put_blob_in_index(proj, b"real.py", "120000", "src/auth.py")
    _assert_stale_block(proj)

    # Divergent resolved target: worktree file digest differs from recorded.
    proj = _make_project(tmp_path / "divergent")
    (proj / "src" / "real.py").write_text("x = 99\n", encoding="utf-8", newline="\n")
    _put_blob_in_index(proj, b"real.py", "120000", "src/auth.py")
    _assert_stale_block(proj)

    # Matching resolved target: digest equals the recorded digest -> not stale.
    proj = _make_project(tmp_path / "matching")
    (proj / "src" / "real.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
    auth = proj / "src" / "auth.py"
    auth.unlink()
    auth.symlink_to("real.py")
    _put_blob_in_index(proj, b"real.py", "120000", "src/auth.py")
    matching = _run_hook(proj)
    assert matching.returncode == 0, matching.stdout + matching.stderr
    assert matching.stdout == "" and matching.stderr == ""

    # Unreadable resolved target (chmod 000): uncomputable -> stale. Guarded
    # subcase: skipped when the test process can still read the file (root).
    proj = _make_project(tmp_path / "unreadable")
    real = proj / "src" / "real.py"
    real.write_text("x = 1\n", encoding="utf-8", newline="\n")
    auth = proj / "src" / "auth.py"
    auth.unlink()
    auth.symlink_to("real.py")
    _put_blob_in_index(proj, b"real.py", "120000", "src/auth.py")
    real.chmod(0o000)
    try:
        if not os.access(real, os.R_OK):
            _assert_stale_block(proj)
            _set_enforcement(proj, "balanced")
            unreadable_warn = _run_hook(proj)
            assert unreadable_warn.returncode == 0
            assert unreadable_warn.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
            assert "stale article: features/auth.md triggered by: src/auth.py" in unreadable_warn.stderr
            assert "Traceback" not in unreadable_warn.stdout + unreadable_warn.stderr
    finally:
        real.chmod(0o644)

    # Worktree-only divergence: staged blob digest matches the recorded
    # digest, so an unstaged worktree edit must not stale the article.
    proj = _make_project(tmp_path / "worktree-divergent")
    _put_blob_in_index(proj, b"x = 1\n", "100644", "src/auth.py")
    (proj / "src" / "auth.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    diverged = _run_hook(proj)
    assert diverged.returncode == 0, diverged.stdout + diverged.stderr
    assert diverged.stdout == "" and diverged.stderr == ""


def test_wiki_staged_non_ascii_path_runs_lint_direction_first(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    (proj / ".brain-79" / "topics").mkdir(exist_ok=True)
    (proj / ".brain-79" / "topics" / "café.md").write_text("# No frontmatter\n", encoding="utf-8")
    _git(proj, "add", ".brain-79/topics/café.md")
    res = _run_hook(proj)
    assert res.returncode != 0
    assert "stale article:" not in res.stderr
    assert "wiki sync check: block" not in res.stderr
    assert "wiki sync check: warn" not in res.stderr
    assert "Traceback" not in res.stdout + res.stderr

    # Valid non-ASCII wiki path staged: lint passes and the stale check is
    # disabled by the staged wiki path, so governed drift alone is silent.
    proj2 = _make_project(tmp_path / "valid")
    _stage_auth_modified(proj2)
    _write_article(proj2, "features/auth.md", _article("auth module governance revised", "src/auth.py", "Auth"))
    _write_article(proj2, "features/café.md", _article("cafe module governance", "src/other.py", "Cafe"))
    _git(proj2, "add", ".brain-79/features/auth.md", ".brain-79/features/café.md")
    res2 = _run_hook(proj2)
    assert res2.returncode == 0, res2.stdout + res2.stderr
    assert "stale article:" not in res2.stderr
    assert "Traceback" not in res2.stdout + res2.stderr


def test_wiki_typechange_and_removal_settle_hook_branches(tmp_path: Path) -> None:
    # Wiki article staged as a typechange (regular file -> symlink whose
    # resolved content fails lint): the C-1 lint branch settles the hook.
    proj = _make_project(tmp_path / "typechange")
    _stage_auth_modified(proj)
    (proj / "evil.md").write_text("# No frontmatter\n", encoding="utf-8")
    article = proj / ".brain-79" / "features" / "auth.md"
    article.unlink()
    article.symlink_to("../../evil.md")
    _git(proj, "add", "--", ".brain-79/features/auth.md")
    res = _run_hook(proj)
    assert res.returncode != 0
    assert "stale article:" not in res.stderr
    assert "wiki sync check: block" not in res.stderr
    assert "Traceback" not in res.stdout + res.stderr

    # Wiki article removal staged alongside governed drift: deletion fires
    # neither branch (accepted coverage gap), so the hook is silent.
    proj2 = _make_project(tmp_path / "removal")
    _stage_auth_modified(proj2)
    _git(proj2, "rm", "-q", ".brain-79/features/auth.md")
    res2 = _run_hook(proj2)
    assert res2.returncode == 0, res2.stdout + res2.stderr
    assert "wiki sync check" not in res2.stderr
    assert "stale article:" not in res2.stderr
    assert "Traceback" not in res2.stdout + res2.stderr


def test_no_wiki_project_hook_exits_silently(tmp_path: Path) -> None:
    proj = tmp_path / "nowiki"
    proj.mkdir(parents=True)
    _git(proj, "init", "-q", "-b", "main")
    _git(proj, "config", "user.email", "hook@example.com")
    _git(proj, "config", "user.name", "Hook Test")
    (proj / "src").mkdir()
    (proj / "src" / "auth.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
    hook = proj / ".git" / "hooks" / "pre-commit"
    hook.write_text(PRE_COMMIT_HOOK_SCRIPT, encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    _git(proj, "add", "-A")
    _git(proj, "commit", "-q", "--no-verify", "-m", "baseline")
    (proj / "src" / "auth.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "src/auth.py")
    res = _run_hook(proj)
    assert res.returncode == 0
    assert res.stdout == "" and res.stderr == ""


# --- fix-probe-c1 (P-1..P-5): interpreter resolution, regex parity, lock cap,
# trailing-space root containment, and restored template protocol facts ---


def _restricted_no_python3_env(tmp_path: Path) -> dict[str, str]:
    """PATH with only git/env/bash and a brain79 shim; python3 unresolvable.

    The brain79 shim's shebang names the real test interpreter, so the hook
    must resolve its stale-set interpreter from that shebang (never ambient
    python3), while early no-op cases must not need any interpreter.
    """
    shim_dir = tmp_path / "nopybin"
    shim_dir.mkdir(parents=True, exist_ok=True)
    for tool in ("git", "env", "bash"):
        real = shutil.which(tool)
        assert real is not None, f"{tool} not found for restricted PATH fixture"
        link = shim_dir / tool
        if not link.exists():
            link.symlink_to(real)
        if sys.platform == "win32":
            # Windows process creation searches PATH by .exe name; the
            # extensionless symlinks above are invisible to the hook's
            # embedded python subprocess calls (bash resolves them).
            exe_link = shim_dir / f"{tool}.exe"
            if not exe_link.exists():
                exe_link.symlink_to(real)
    real_brain79 = _bin_dir() / "brain79"
    shim = shim_dir / "brain79"
    shim.write_text(
        f"#!{sys.executable}\n"
        "import runpy, sys\n"
        f"sys.argv[0] = {str(real_brain79)!r}\n"
        f"runpy.run_path({str(real_brain79)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    shim.chmod(0o755)
    if sys.platform == "win32":
        exe_shim = shim_dir / "brain79.exe"
        if not exe_shim.exists():
            exe_shim.write_bytes(shim.read_bytes())
            exe_shim.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PATH"] = str(shim_dir)
    if sys.platform == "win32":
        # The hook's embedded python calls git via CreateProcess, which
        # resolves the shim symlink without following it for DLL search:
        # git.exe then fails with STATUS_DLL_NOT_FOUND unless its mingw
        # runtime directory is also on PATH. That directory carries no
        # python3, so the restricted premise is preserved.
        _real_git = shutil.which("git")
        if _real_git:
            _mingw_bin = Path(_real_git).parent.parent / "mingw64" / "bin"
            if _mingw_bin.is_dir():
                env["PATH"] = f"{env['PATH']}{os.pathsep}{_mingw_bin}"
    env["HOME"] = str(home)
    env.pop("BRAIN79_SKIP_WIKI_CHECK", None)
    env.pop("XDG_BIN_HOME", None)
    assert shutil.which("python3", path=env["PATH"]) is None
    return env


def _run_hook_no_python3(proj: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    hook = proj / ".git" / "hooks" / "pre-commit"
    return subprocess.run(_hook_cmd(hook), cwd=proj, env=env, capture_output=True, text=True)


@pytest.mark.skipif(sys.platform == "win32", reason="restricted-PATH/no-python3 premise is POSIX-shaped (MSYS2 vs CreateProcess PATH and DLL search semantics differ); shebang-resolution coverage on Windows comes from the shimmed subcases of test_strict_mode_blocks_and_non_strict_warns")
def test_stale_check_without_python3_on_path(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    env = _restricted_no_python3_env(tmp_path / "case-a")

    # (b) Clean index (nothing staged) with no python3: silent rc0.
    clean = _run_hook_no_python3(proj, env)
    assert clean.returncode == 0, clean.stdout + clean.stderr
    assert clean.stdout == "" and clean.stderr == ""

    # (a) Balanced stale with no python3: warn rc0 with the C-4 message.
    _stage_auth_modified(proj)
    _set_enforcement(proj, "balanced")
    balanced = _run_hook_no_python3(proj, env)
    assert balanced.returncode == 0, balanced.stdout + balanced.stderr
    assert balanced.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "stale article: features/auth.md triggered by: src/auth.py" in balanced.stderr
    assert "command not found" not in balanced.stdout + balanced.stderr
    assert "Traceback" not in balanced.stdout + balanced.stderr

    # (a) Strict stale with no python3: block rc1.
    schema = proj / ".brain-79" / "SCHEMA.md"
    schema.write_text(
        schema.read_text(encoding="utf-8").replace("enforcement: balanced", "enforcement: strict", 1),
        encoding="utf-8", newline="\n",
    )
    strict = _run_hook_no_python3(proj, env)
    assert strict.returncode == 1, strict.stdout + strict.stderr
    assert strict.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in strict.stderr
    assert "command not found" not in strict.stdout + strict.stderr
    assert "Traceback" not in strict.stdout + strict.stderr

    # (c) Lock absent from the index with no python3: silent rc0.
    _git(proj, "rm", "-q", "--cached", ".brain-79/drift.lock")
    absent = _run_hook_no_python3(proj, env)
    assert absent.returncode == 0, absent.stdout + absent.stderr
    assert absent.stdout == "" and absent.stderr == ""


@pytest.mark.skipif(sys.platform == "win32", reason="trailing-newline filenames are not representable on Windows")
def test_trailing_newline_decoy_wiki_path_does_not_disable_stale_check(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    # Decoy filename ending in a literal newline: the C-1 bash regex does
    # not match it, so it must not disable the stale-set check either.
    decoy_rel = ".brain-79/decoy.md\n"
    (proj / ".brain-79" / "decoy.md\n").write_text("# decoy\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "--", decoy_rel)
    res = _run_hook(proj)
    assert res.returncode == 1, res.stdout + res.stderr
    assert res.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in res.stderr
    assert "lock-error" not in res.stderr
    assert "Traceback" not in res.stdout + res.stderr


def test_padded_valid_lock_above_size_cap_takes_c4_path(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    _stage_auth_modified(proj)
    valid_digest = "sha256:" + "0" * 16
    valid_lock = {
        "version": "2.0",
        "articles": {
            "features/auth.md": {"digest": valid_digest, "count": 1, "targets": {"src/auth.py": valid_digest}},
        },
    }
    # Refresh worktree article+lock so the C-1 lint branch passes; the stale
    # check then reads only the padded index blob put below.
    _write_article(proj, "features/auth.md", _article("auth module governance revised", "src/auth.py", "Auth"))
    raw = json.dumps(valid_lock).encode()
    padded = raw + b" " * (10485761 + 100 - len(raw))
    assert len(padded) > 10485761
    _put_lock_blob_in_index(proj, padded)
    strict = _run_hook(proj)
    assert strict.returncode == 1, strict.stdout + strict.stderr
    assert strict.stderr.splitlines()[0] == "brain79 wiki sync check: block"
    assert "stale article: features/auth.md triggered by: src/auth.py" in strict.stderr
    assert "lock-error" not in strict.stderr
    assert "Traceback" not in strict.stdout + strict.stderr

    balanced_env_proj = proj
    _set_enforcement(balanced_env_proj, "balanced")
    balanced = _run_hook(balanced_env_proj)
    assert balanced.returncode == 0, balanced.stdout + balanced.stderr
    assert balanced.stderr.splitlines()[0] == "brain79 wiki sync check: warn"
    assert "stale article: features/auth.md triggered by: src/auth.py" in balanced.stderr
    assert "lock-error" not in balanced.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="trailing-space directory names are stripped by Win32")
def test_symlink_match_in_trailing_space_project_root_is_not_stale(tmp_path: Path) -> None:
    proj = _make_project(tmp_path, proj_name="proj ")
    (proj / "src" / "real.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
    auth = proj / "src" / "auth.py"
    auth.unlink()
    auth.symlink_to("real.py")
    _put_blob_in_index(proj, b"real.py", "120000", "src/auth.py")
    res = _run_hook(proj)
    assert res.returncode == 0, res.stdout + res.stderr
    assert res.stdout == "" and res.stderr == ""


def test_agents_template_restores_protocol_facts() -> None:
    root = _repo_root()
    text = (root / "src/brain79/templates/AGENTS.md").read_text(encoding="utf-8")
    assert "or `uv tool ensurepath`" in text
    assert "only when explicitly requested by the user" in text
    assert "Do not record session summaries after every interactive conversational turn" in text
    assert "sub-agent" in text
    assert "on-demand `brain79-wiki` skill" in text
    assert "key business constants" in text
    assert ON_DEMAND_SENTENCE in text
    assert TYPE_C_SENTENCE in text
    assert len((root / "src/brain79/templates/AGENTS.md").read_bytes()) <= 6800


# --- fix-probe-c2 (R-1): malformed index lock must fail closed (C-16) even
# when no MDT path is staged (pure addition or empty index); the silent
# empty-stale-set outcome happens only after lock validation in python. ---


def test_malformed_lock_without_mdt_paths_fails_closed(tmp_path: Path) -> None:
    proj = _make_project(tmp_path)
    # Commit a malformed lock into HEAD/index so the index lock exists
    # while nothing MDT is staged later (pure addition / empty index).
    _put_lock_blob_in_index(proj, b"{not json\n")
    _git(proj, "commit", "-q", "--no-verify", "-m", "malformed lock baseline")

    def _schema_replace(old: str, new: str) -> None:
        schema = proj / ".brain-79" / "SCHEMA.md"
        schema.write_text(
            schema.read_text(encoding="utf-8").replace(old, new, 1),
            encoding="utf-8", newline="\n",
        )

    # Pure-addition staged file only (no MDT): strict lock-error rc1.
    (proj / "src" / "brand_new.py").write_text("n = 1\n", encoding="utf-8", newline="\n")
    _git(proj, "add", "src/brand_new.py")
    strict_add = _run_hook(proj)
    assert strict_add.returncode == 1, strict_add.stdout + strict_add.stderr
    assert strict_add.stdout == ""
    assert strict_add.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]
    assert "Traceback" not in strict_add.stdout + strict_add.stderr

    # Pure addition under balanced: lock-error line, commit proceeds rc0.
    _schema_replace("enforcement: strict", "enforcement: balanced")
    balanced_add = _run_hook(proj)
    assert balanced_add.returncode == 0, balanced_add.stdout + balanced_add.stderr
    assert balanced_add.stdout == ""
    assert balanced_add.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Empty index (nothing staged) with malformed lock: same fail-closed.
    _schema_replace("enforcement: balanced", "enforcement: strict")
    _git(proj, "reset", "-q", "--", "src/brand_new.py")
    (proj / "src" / "brand_new.py").unlink()
    strict_empty = _run_hook(proj)
    assert strict_empty.returncode == 1, strict_empty.stdout + strict_empty.stderr
    assert strict_empty.stdout == ""
    assert strict_empty.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Malformed lock plus a staged MDT path still lock-errors (no regression).
    _stage_auth_modified(proj)
    strict_mdt = _run_hook(proj)
    assert strict_mdt.returncode == 1, strict_mdt.stdout + strict_mdt.stderr
    assert strict_mdt.stderr.splitlines() == ["brain79 wiki sync check: lock-error"]

    # Valid lock plus pure addition: silent rc0, no false lock-error.
    proj2 = _make_project(tmp_path / "valid")
    (proj2 / "src" / "brand_new.py").write_text("n = 1\n", encoding="utf-8", newline="\n")
    _git(proj2, "add", "src/brand_new.py")
    valid_add = _run_hook(proj2)
    assert valid_add.returncode == 0, valid_add.stdout + valid_add.stderr
    assert valid_add.stdout == "" and valid_add.stderr == ""


def test_matrix_guard_rejects_gutted_assertions() -> None:
    # R-2 regression: the AC-13 matrix guard logic must reject a mapped
    # test gutted to a bare always-truthy result assertion (`assert res`),
    # reject `assert True` and invocation-free bodies, and accept real
    # behavioral checks on the invoked result.
    def _meaningful_for(source: str) -> bool:
        tree = ast.parse(source)
        fn_node = tree.body[0]
        invoked = _invoked_vars_from(fn_node)
        found = [n for n in ast.walk(fn_node) if isinstance(n, ast.Assert)]
        assert found, "fixture source must contain an assert"
        return any(_assertion_is_meaningful(a, ["_run_hook"], invoked) for a in found)

    assert not _meaningful_for("def t(p):\n    res = _run_hook(p)\n    assert res\n")
    assert not _meaningful_for("def t(p):\n    res = _run_hook(p)\n    assert True\n")
    assert not _meaningful_for("def t(p):\n    assert True\n")
    assert not _meaningful_for("def t(p):\n    assert res\n")
    assert _meaningful_for("def t(p):\n    res = _run_hook(p)\n    assert res.returncode == 0\n") is True
    assert _meaningful_for('def t(p):\n    res = _run_hook(p)\n    assert "stale article:" in res.stderr\n') is True
    assert _meaningful_for('def t(p):\n    res = _run_hook(p)\n    assert res.stdout == ""\n') is True


# --- Stage 2 (C-9/C-10): doctor hook status tokens and sync upgrade path ---

V1_HOOK_BYTES = (
    b"#!/usr/bin/env bash\n"
    b"# brain-79 pre-commit hook: validate wiki changes via lint --strict\n"
    b"set -e\n"
    b"\n"
    b"# Augment PATH so non-interactive shells and GUI clients locate brain79\n"
    b'export PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$XDG_BIN_HOME:$USERPROFILE/.local/bin"\n'
    b"\n"
    b"# Find staged wiki files\n"
    b'STAGED=$(git diff --cached --name-only --diff-filter=ACM | grep -E "^\\.brain-79/(.*\\.md|drift\\.lock)$" || true)\n'
    b'if [ -z "$STAGED" ]; then\n'
    b"    exit 0\n"
    b"fi\n"
    b"\n"
    b"# Run lint --strict (fails on issues, blocks commit)\n"
    b"brain79 --project-root . lint --strict\n"
)
V1_HOOK_SHA256 = "098c5df2c1da2435d0b791a4e40477fbc493755dbf2d62edd1d2b952857f03c0"
V2_HOOK_BYTES = PRE_COMMIT_HOOK_SCRIPT.encode()
THIRD_PARTY_HOOK_BYTES = b'#!/bin/sh\n. "$(dirname -- "$0")/_/husky.sh"\nnpx lint-staged\n'
LOCAL_HOOK_BYTES = b"#!/bin/sh\n# brain-79 pre-commit hook custom local edits\necho local\n"


def _hook_path(proj: Path) -> Path:
    return proj / ".git" / "hooks" / "pre-commit"


def _set_hook(proj: Path, data: bytes, mode: int) -> Path:
    hook = _hook_path(proj)
    if hook.is_symlink() or hook.exists():
        try:
            hook.chmod(0o666)
        except OSError:
            pass
        hook.unlink()
    hook.write_bytes(data)
    hook.chmod(mode)
    return hook


def _assert_hook_mode(path: Path, expected: int) -> None:
    # POSIX permission bits do not exist on Windows (chmod maps to the
    # read-only attribute only); mode-matrix assertions are POSIX-only.
    if sys.platform != "win32":
        assert _hook_mode(path) == expected


def _hook_mode(path: Path) -> int:
    return stat.S_IMODE(path.lstat().st_mode)


def _doctor_git_hooks_check(proj: Path) -> DoctorCheck:
    report = run_doctor(project_root=proj, wiki_root=proj / ".brain-79")
    checks = [c for c in report.checks if c.category == "git_hooks"]
    assert len(checks) == 1
    return checks[0]


def _assert_hook_token(proj: Path, token: str, status: str) -> None:
    check = _doctor_git_hooks_check(proj)
    assert check.message.count("hook status:") == 1, check.message
    assert f"hook status: {token}" in check.message
    assert check.status == status, (check.message, check.actionable)


def test_doctor_reports_hook_status_tokens(tmp_path: Path) -> None:
    assert hashlib.sha256(V1_HOOK_BYTES).hexdigest() == V1_HOOK_SHA256
    proj = _make_project(tmp_path)
    hook = _hook_path(proj)

    # current + executable -> ok
    assert hook.read_bytes() == V2_HOOK_BYTES
    _assert_hook_token(proj, "current", "ok")

    # current but non-executable -> warning with chmod +x actionable
    hook.chmod(0o644)
    if sys.platform == "win32":
        _assert_hook_token(proj, "current", "ok")
    else:
        _assert_hook_token(proj, "current", "warning")
        check = _doctor_git_hooks_check(proj)
        assert check.actionable is not None and "chmod +x" in check.actionable

    # outdated (pinned v1 bytes) + executable -> warning
    _set_hook(proj, V1_HOOK_BYTES, 0o755)
    _assert_hook_token(proj, "outdated", "warning")

    # outdated + non-executable -> warning with chmod +x regardless of token
    _set_hook(proj, V1_HOOK_BYTES, 0o644)
    _assert_hook_token(proj, "outdated", "warning")
    if sys.platform != "win32":
        check = _doctor_git_hooks_check(proj)
        assert check.actionable is not None and "chmod +x" in check.actionable

    # brain-79 marked but neither current nor v1 -> locally-modified
    _set_hook(proj, LOCAL_HOOK_BYTES, 0o755)
    _assert_hook_token(proj, "locally-modified", "warning")

    # third-party + executable -> ok; third-party + non-executable -> warning/chmod
    _set_hook(proj, THIRD_PARTY_HOOK_BYTES, 0o755)
    _assert_hook_token(proj, "third-party", "ok")
    _set_hook(proj, THIRD_PARTY_HOOK_BYTES, 0o644)
    if sys.platform == "win32":
        _assert_hook_token(proj, "third-party", "ok")
    else:
        _assert_hook_token(proj, "third-party", "warning")
        check = _doctor_git_hooks_check(proj)
        assert check.actionable is not None and "chmod +x" in check.actionable

    # Binary/non-UTF-8 bytes with the marker: raw-byte classification must not crash.
    _set_hook(proj, b"\xff\xfe# brain-79 pre-commit hook\n\x00\xff", 0o755)
    _assert_hook_token(proj, "locally-modified", "warning")

    # CRLF variant of the v2 template is not current (no newline normalization).
    _set_hook(proj, V2_HOOK_BYTES.replace(b"\n", b"\r\n"), 0o755)
    _assert_hook_token(proj, "locally-modified", "warning")

    # Missing hook inside a git project -> missing token, warning.
    hook.unlink()
    _assert_hook_token(proj, "missing", "warning")

    # Non-regular paths -> locally-modified (lstat precedence).
    hook.mkdir()
    _assert_hook_token(proj, "locally-modified", "warning")
    hook.rmdir()

    target = proj / "hook-target.sh"
    target.write_bytes(V2_HOOK_BYTES)
    hook.symlink_to(target)
    _assert_hook_token(proj, "locally-modified", "warning")
    hook.unlink()

    hook.symlink_to(proj / "does-not-exist.sh")
    _assert_hook_token(proj, "locally-modified", "warning")
    hook.unlink()

    # Unreadable regular file -> locally-modified (when the OS enforces it).
    _set_hook(proj, LOCAL_HOOK_BYTES, 0o000)
    try:
        hook.read_bytes()
        readable = True
    except OSError:
        readable = False
    if not readable:
        _assert_hook_token(proj, "locally-modified", "warning")
    hook.chmod(0o644)

    # No .git directory: C-9 token duty does not apply (no `hook status:` token).
    nogit = tmp_path / "nogit"
    nogit.mkdir()
    _brain79(nogit, "init", "--no-git")
    assert not (nogit / ".git").exists()
    check = _doctor_git_hooks_check(nogit)
    assert "hook status:" not in check.message


def test_sync_upgrades_outdated_and_preserves_local_or_third_party_hooks(tmp_path: Path) -> None:
    assert hashlib.sha256(V1_HOOK_BYTES).hexdigest() == V1_HOOK_SHA256
    proj = _make_project(tmp_path)
    hook = _hook_path(proj)

    # Current hook: bytes and mode unchanged by update-project.
    before_mode = _hook_mode(hook)
    _brain79(proj, "update-project")
    assert hook.read_bytes() == V2_HOOK_BYTES
    _assert_hook_mode(hook, before_mode)

    # Non-executable current hook: executable bit left unchanged (not chmodded).
    hook.chmod(0o640)
    _brain79(proj, "update-project")
    assert hook.read_bytes() == V2_HOOK_BYTES
    _assert_hook_mode(hook, 0o640)

    # Outdated hook upgraded to v2; mode = existing bits OR 0o111.
    _set_hook(proj, V1_HOOK_BYTES, 0o640)
    _brain79(proj, "update-project")
    assert hook.read_bytes() == V2_HOOK_BYTES
    _assert_hook_mode(hook, 0o640 | 0o111)

    # Locally-modified (brain-79 marked) hook preserved byte- and mode-identical.
    _set_hook(proj, LOCAL_HOOK_BYTES, 0o755)
    _brain79(proj, "update-project")
    assert hook.read_bytes() == LOCAL_HOOK_BYTES
    _assert_hook_mode(hook, 0o755)

    # Third-party hook preserved.
    _set_hook(proj, THIRD_PARTY_HOOK_BYTES, 0o755)
    _brain79(proj, "update-project")
    assert hook.read_bytes() == THIRD_PARTY_HOOK_BYTES
    _assert_hook_mode(hook, 0o755)

    # Unreadable regular hook preserved untouched, no crash (when unenforceable, bytes still checked).
    _set_hook(proj, LOCAL_HOOK_BYTES, 0o000)
    changed, _msg = sync_git_hooks(proj)
    assert changed is False
    hook.chmod(0o644)
    assert hook.read_bytes() == LOCAL_HOOK_BYTES

    # Directory at the hook path preserved untouched.
    hook.unlink()
    hook.mkdir()
    sentinel = hook / "keep.txt"
    sentinel.write_text("keep\n", encoding="utf-8")
    _brain79(proj, "update-project")
    assert hook.is_dir() and not hook.is_symlink()
    assert sentinel.read_text(encoding="utf-8") == "keep\n"
    sentinel.unlink()
    hook.rmdir()

    # Symlink (even to outdated bytes) preserved; link target unmodified.
    target = proj / "hook-target.sh"
    target.write_bytes(V1_HOOK_BYTES)
    target.chmod(0o640)
    hook.symlink_to(target)
    _brain79(proj, "update-project")
    def _norm_link(value: str) -> str:
        # Windows may return extended-length (\\?\\) paths from readlink.
        return os.path.normpath(value.removeprefix("\\\\?\\"))

    assert hook.is_symlink() and _norm_link(os.readlink(hook)) == _norm_link(str(target))
    assert target.read_bytes() == V1_HOOK_BYTES
    _assert_hook_mode(target, 0o640)
    hook.unlink()

    # Dangling symlink preserved; its missing target is NOT created.
    dangling_target = proj / "dangling-target.sh"
    hook.symlink_to(dangling_target)
    _brain79(proj, "update-project")
    assert hook.is_symlink()
    assert not dangling_target.exists()
    hook.unlink()

    # Missing hook installed as v2 with executable bits.
    _brain79(proj, "update-project")
    assert hook.read_bytes() == V2_HOOK_BYTES
    assert sys.platform == "win32" or _hook_mode(hook) & 0o111 == 0o111

    # Dry-run writes nothing: outdated hook stays outdated...
    _set_hook(proj, V1_HOOK_BYTES, 0o644)
    _brain79(proj, "update-project", "--dry-run")
    assert hook.read_bytes() == V1_HOOK_BYTES
    # ...and a missing hooks directory is not created.
    hook.unlink()
    shutil.rmtree(proj / ".git" / "hooks")
    _brain79(proj, "update-project", "--dry-run")
    assert not (proj / ".git" / "hooks").exists()
    (proj / ".git" / "hooks").mkdir()

    # init --no-git-hooks (existing wiki) leaves a missing hook missing.
    _brain79(proj, "init", "--no-git-hooks")
    assert not hook.exists() and not hook.is_symlink()

    # init --upgrade --no-git-hooks forwards the opt-out: outdated hook untouched.
    _set_hook(proj, V1_HOOK_BYTES, 0o644)
    _brain79(proj, "init", "--upgrade", "--no-git-hooks")
    assert hook.read_bytes() == V1_HOOK_BYTES

    # init --upgrade without the opt-out syncs hooks again.
    _brain79(proj, "init", "--upgrade")
    assert hook.read_bytes() == V2_HOOK_BYTES
    assert sys.platform == "win32" or _hook_mode(hook) & 0o111 == 0o111

    # No .git directory: sync writes nothing and creates no .git.
    nogit = tmp_path / "nogit"
    nogit.mkdir()
    _brain79(nogit, "init", "--no-git")
    changed, _msg = sync_git_hooks(nogit)
    assert changed is False
    _brain79(nogit, "update-project")
    assert not (nogit / ".git").exists()


def test_sync_upgrades_readonly_outdated_hooks(tmp_path: Path) -> None:
    # F-1 regression: read-only outdated hooks must upgrade, mode |= 0o111.
    proj = _make_project(tmp_path)
    hook = _hook_path(proj)
    # Final mode is always original | 0o111; the temporary owner-write
    # grant used for the overwrite never survives unless already present.
    for mode_in, mode_out in (
        (0o444, 0o555),
        (0o555, 0o555),
        (0o500, 0o511),
        (0o455, 0o555),
        (0o400, 0o511),
        (0o644, 0o755),
    ):
        _set_hook(proj, V1_HOOK_BYTES, mode_in)
        _brain79(proj, "update-project")
        assert hook.read_bytes() == V2_HOOK_BYTES
        _assert_hook_mode(hook, mode_out)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits are not enforced on Windows")
def test_doctor_and_sync_preserve_hook_behind_unreadable_hooks_dir(tmp_path: Path) -> None:
    # F-2 regression: hooks dir chmod 000 makes lstat fail with EACCES; the
    # hook exists but cannot be stat'ed -> locally-modified, never missing,
    # and sync must preserve it without any write attempt or crash.
    proj = _make_project(tmp_path)
    hook = _hook_path(proj)
    hooks_dir = proj / ".git" / "hooks"
    hooks_dir.chmod(0o000)
    try:
        _assert_hook_token(proj, "locally-modified", "warning")
        changed, _msg = sync_git_hooks(proj)
        assert changed is False
        _brain79(proj, "update-project")
    finally:
        hooks_dir.chmod(0o755)
    assert hook.read_bytes() == V2_HOOK_BYTES


# --- Stage 3 (C-11/C-12/C-13/C-15): template policy sentences and final sync ---

ON_DEMAND_SENTENCE = "On-demand recording applies only to session summaries and session-closing records."
TYPE_C_SENTENCE = (
    "Updating governing articles in the same commit as the code that changes governed behavior "
    "is a completion criterion under Type C triage."
)
TEMPLATE_SOURCE_PATHS = [
    "src/brain79/templates/AGENTS.md",
    "src/brain79/templates/HARNESS_COMPACT.md",
    "src/brain79/templates/SKILL.md",
]
GENERATED_COPY_PATHS = [
    "AGENTS.md",
    "CLAUDE.md",
    ".cursor/rules/brain79.mdc",
    ".github/copilot-instructions.md",
    ".agents/plugins/brain79/skills/brain79-wiki/SKILL.md",
]
POLICY_SURFACES = TEMPLATE_SOURCE_PATHS + GENERATED_COPY_PATHS


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def test_templates_state_on_demand_applies_only_to_summaries_and_session_closing_records() -> None:
    root = _repo_root()
    for rel in POLICY_SURFACES:
        text = (root / rel).read_text(encoding="utf-8")
        assert ON_DEMAND_SENTENCE in text, f"on-demand sentence missing from {rel}"
    agents_template = (root / "src/brain79/templates/AGENTS.md").read_bytes()
    assert len(agents_template) <= 6800, f"AGENTS template is {len(agents_template)} bytes, cap 6800"


def test_templates_state_type_c_completion_criterion() -> None:
    root = _repo_root()
    for rel in POLICY_SURFACES:
        text = (root / rel).read_text(encoding="utf-8")
        assert TYPE_C_SENTENCE in text, f"Type C sentence missing from {rel}"


def test_output_and_templates_never_document_force_commit_flag() -> None:
    root = _repo_root()
    assert "git commit --force" not in PRE_COMMIT_HOOK_SCRIPT
    for rel in POLICY_SURFACES:
        text = (root / rel).read_text(encoding="utf-8")
        assert "git commit --force" not in text, f"force commit flag documented in {rel}"


def _invoked_vars_from(node: ast.AST) -> dict[str, str]:
    """Map names assigned from a call in `node` to that call's source text."""
    invoked: dict[str, str] = {}
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign) and isinstance(sub.value, ast.Call):
            call_text = ast.unparse(sub.value)
            for target in sub.targets:
                elts = target.elts if isinstance(target, ast.Tuple) else [target]
                for elt in elts:
                    if isinstance(elt, ast.Name):
                        invoked[elt.id] = call_text
    return invoked


def _assertion_is_meaningful(assert_node: ast.Assert, markers: list[str], invoked_vars: dict[str, str]) -> bool:
    """True when an assert behaviorally checks an invoked result.

    Bare Name/Constant assertions (`assert res`, `assert True`) never
    count: the assertion must contain a comparison or boolean combination
    (e.g. `res.returncode == 0`, `"stale article:" in res.stderr`,
    `res.stdout == ""`) and reference a class marker directly, a result
    variable assigned from a marked invocation, any invoked result, or
    a call.
    """
    if not any(isinstance(part, (ast.Compare, ast.BoolOp)) for part in ast.walk(assert_node)):
        return False
    text = ast.unparse(assert_node)
    if any(marker in text for marker in markers):
        return True
    if any(
        re.search(rf"\b{re.escape(var)}\b", text)
        and any(marker in inv for marker in markers)
        for var, inv in invoked_vars.items()
    ):
        return True
    if any(re.search(rf"\b{re.escape(var)}\b", text) for var in invoked_vars):
        return True
    return any(isinstance(part, ast.Call) for part in ast.walk(assert_node))


def test_hook_matrix_covers_required_cases() -> None:
    # Coverage inventory: C-13 case class -> behavioral test function(s)
    # that exercise it against the real hook/doctor/sync surfaces. Every
    # mapped function must exist in this module AND be collected by
    # pytest; removing, renaming, or breaking collection of any mapped
    # behavioral test fails here. The mapped tests are the coverage.
    class_map = {
        "lint-direction-first": ["test_existing_lint_direction_runs_first"],
        "modified-deleted-unicode-governed": ["test_stale_set_covers_modified_deleted_and_unicode_governed_paths"],
        "warn-block-enforcement-modes": ["test_strict_mode_blocks_and_non_strict_warns"],
        "message-checklist-bypass-lines": ["test_message_lists_stale_articles_checklist_and_bypass_lines"],
        "env-bypass-skips-only-new-check": ["test_env_bypass_skips_only_new_check"],
        "pure-addition-not-reported": ["test_pure_addition_absent_from_drift_lock_is_not_reported"],
        "read-only-hook": ["test_hook_check_leaves_worktree_index_and_drift_lock_unchanged"],
        "noop-cases": ["test_noop_without_lock_targets_or_stale_set"],
        "hook-template-anchors": ["test_hook_template_shebang_v2_marker_and_literal_anchors"],
        "malformed-lock-json-missing-articles-control-article-key-oversized-unreadable": [
            "test_malformed_or_unreadable_lock_fails_closed_per_enforcement_profile"
        ],
        "lock-missing-version-or-entry-fields": ["test_lock_missing_version_or_entry_fields_fails_closed"],
        "lock-control-char-target-key": ["test_lock_control_character_in_target_key_fails_closed"],
        "non-regular-modes-160000-040000": ["test_non_regular_index_modes_for_governed_paths_are_stale"],
        "governed-oversized-or-unreadable-blob": ["test_oversized_or_unreadable_governed_blob_is_stale"],
        "symlink-loop-dangling-escaping-oversized-divergent-and-matching": [
            "test_symlink_resolution_failures_are_stale_and_match_is_not"
        ],
        "symlink-escaping-root-existing-outside-file": [
            "test_symlink_resolution_failures_are_stale_and_match_is_not"
        ],
        "symlink-unreadable-resolved-target": [
            "test_symlink_resolution_failures_are_stale_and_match_is_not"
        ],
        "wiki-non-ascii-staged-lint-first": ["test_wiki_staged_non_ascii_path_runs_lint_direction_first"],
        "wiki-typechange-and-removal-settles-branches": ["test_wiki_typechange_and_removal_settle_hook_branches"],
        "no-wiki-project-silent-noop": ["test_no_wiki_project_hook_exits_silently"],
        "doctor-hook-status-tokens": ["test_doctor_reports_hook_status_tokens"],
        "sync-upgrade-preserve-optouts-dryrun": ["test_sync_upgrades_outdated_and_preserves_local_or_third_party_hooks"],
        "sync-readonly-outdated-hook": ["test_sync_upgrades_readonly_outdated_hooks"],
        "unreadable-hooks-dir-preserved": ["test_doctor_and_sync_preserve_hook_behind_unreadable_hooks_dir"],
        "template-on-demand-sentence": ["test_templates_state_on_demand_applies_only_to_summaries_and_session_closing_records"],
        "template-type-c-sentence": ["test_templates_state_type_c_completion_criterion"],
        "no-force-commit-flag": ["test_output_and_templates_never_document_force_commit_flag"],
        "no-python3-interpreter-resolution": ["test_stale_check_without_python3_on_path"],
        "trailing-newline-decoy-wiki-path": ["test_trailing_newline_decoy_wiki_path_does_not_disable_stale_check"],
        "padded-valid-lock-above-cap": ["test_padded_valid_lock_above_size_cap_takes_c4_path"],
        "trailing-space-project-root-symlink": ["test_symlink_match_in_trailing_space_project_root_is_not_stale"],
        "template-protocol-facts-restored": ["test_agents_template_restores_protocol_facts"],
        "malformed-lock-without-mdt-fails-closed": ["test_malformed_lock_without_mdt_paths_fails_closed"],
        "matrix-guard-rejects-gutted-assertions": ["test_matrix_guard_rejects_gutted_assertions"],
        "matrix-guard-itself": ["test_hook_matrix_covers_required_cases"],
    }
    required = sorted({name for names in class_map.values() for name in names})
    module = sys.modules[__name__]
    for name in required:
        fn = getattr(module, name, None)
        assert callable(fn), f"mapped behavioral test missing from module: {name}"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", str(Path(__file__).resolve())],
        capture_output=True, text=True, env=_env(),
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for name in required:
        assert re.search(rf"(?:Function {re.escape(name)}\b|::{re.escape(name)}\b)", proc.stdout), (
            f"mapped behavioral test not collected: {name}"
        )
    # AST honesty check (fix-probe-c1 P-7): every mapped function must keep
    # an invocation of its class surface (hook / doctor / CLI / template
    # marker) and at least one assert that references that invocation,
    # directly or through a result variable assigned from the call.
    # Gutting a mapped test's assertions down to `assert True` (or removing
    # the invocation) fails here even when the name still collects.
    class_markers = {
        "lint-direction-first": ["_run_hook"],
        "modified-deleted-unicode-governed": ["_run_hook"],
        "warn-block-enforcement-modes": ["_run_hook"],
        "message-checklist-bypass-lines": ["_run_hook"],
        "env-bypass-skips-only-new-check": ["_run_hook"],
        "pure-addition-not-reported": ["_run_hook"],
        "read-only-hook": ["_run_hook", "snapshot"],
        "noop-cases": ["_run_hook"],
        "hook-template-anchors": ["PRE_COMMIT_HOOK_SCRIPT"],
        "malformed-lock-json-missing-articles-control-article-key-oversized-unreadable": ["_run_hook"],
        "lock-missing-version-or-entry-fields": ["_run_hook"],
        "lock-control-char-target-key": ["_run_hook"],
        "non-regular-modes-160000-040000": ["_run_hook"],
        "governed-oversized-or-unreadable-blob": ["_run_hook"],
        "symlink-loop-dangling-escaping-oversized-divergent-and-matching": ["_run_hook"],
        "symlink-escaping-root-existing-outside-file": ["_run_hook"],
        "symlink-unreadable-resolved-target": ["_run_hook"],
        "wiki-non-ascii-staged-lint-first": ["_run_hook"],
        "wiki-typechange-and-removal-settles-branches": ["_run_hook"],
        "no-wiki-project-silent-noop": ["_run_hook"],
        "doctor-hook-status-tokens": ["_assert_hook_token", "_doctor_git_hooks_check"],
        "sync-upgrade-preserve-optouts-dryrun": ["_brain79", "sync_git_hooks"],
        "sync-readonly-outdated-hook": ["_brain79", "sync_git_hooks"],
        "unreadable-hooks-dir-preserved": ["_assert_hook_token", "sync_git_hooks", "_brain79"],
        "template-on-demand-sentence": ["ON_DEMAND_SENTENCE"],
        "template-type-c-sentence": ["TYPE_C_SENTENCE"],
        "no-force-commit-flag": ["git commit --force"],
        "no-python3-interpreter-resolution": ["_run_hook_no_python3"],
        "trailing-newline-decoy-wiki-path": ["_run_hook"],
        "padded-valid-lock-above-cap": ["_run_hook"],
        "trailing-space-project-root-symlink": ["_run_hook"],
        "template-protocol-facts-restored": ["uv tool ensurepath"],
        "malformed-lock-without-mdt-fails-closed": ["_run_hook"],
        "matrix-guard-rejects-gutted-assertions": ["_meaningful_for"],
        "matrix-guard-itself": ["pytest", "--collect-only"],
    }
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    funcs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    for class_name, names in class_map.items():
        markers = class_markers[class_name]
        for name in names:
            node = funcs[name]
            whole = ast.unparse(node)
            assert any(marker in whole for marker in markers), (
                f"{class_name}: {name} lost its invocation markers {markers}"
            )
            invoked_vars = _invoked_vars_from(node)
            meaningful = any(
                _assertion_is_meaningful(sub, markers, invoked_vars)
                for sub in ast.walk(node)
                if isinstance(sub, ast.Assert)
            )
            assert meaningful, f"{class_name}: {name} has no assert referencing invocation markers {markers}"
