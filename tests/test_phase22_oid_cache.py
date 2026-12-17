"""Phase 22 S3 tests: git-OID content-hash cache (AC-6..AC-9)."""

from __future__ import annotations

import builtins
import json
from pathlib import Path
import re
import subprocess
from typing import Any
from unittest.mock import patch

from brain79.config import project_context
from brain79.core.drift import (
    WorkspaceIndex,
    compute_applies_to_manifest,
    compute_file_content_digest,
    load_drift_lock,
)
import brain79.core.drift as drift_mod
from brain79.core.init_project import init_project
from brain79.core.navigation import regenerate_index_navigation
from brain79.core.session_commit import commit_session
from conftest import strip_seeded_foundational_articles

AUTH_V1 = "def login() -> bool:\n    return True\n"
AUTH_V2 = "def login() -> bool:\n    return False\n"
_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{16}$")
_OID_RE = re.compile(r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _auth_article(body_line: str) -> str:
    return (
        "---\n"
        "type: feature\n"
        "summary: auth login governance\n"
        "status: shipped\n"
        "version: 0.1.0\n"
        "applies_to:\n"
        "  - src/auth.py\n"
        "last_updated: 2026-12-16\n"
        "---\n\n"
        "# Auth\n\n"
        "## Overview\n\n"
        f"{body_line}\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def _topic_article(title: str, summary: str) -> str:
    return (
        "---\n"
        "type: topic\n"
        f"summary: {summary}\n"
        "last_updated: 2026-12-16\n"
        "---\n\n"
        f"# {title}\n\n"
        "## Overview\n\n"
        "Topic body.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def build_oid_wiki(repo: Path) -> Path:
    """Git repo + wiki whose features/auth.md governs committed src/auth.py (clean)."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "auth.py").write_text(AUTH_V1, encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    with project_context(repo, w_root):
        target = w_root / "features" / "auth.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_auth_article("Auth login implementation."), encoding="utf-8")
        regenerate_index_navigation(w_root, rebuild=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "oid cache fixture wiki")
    return w_root


def _stage0_oid(repo: Path, rel: str) -> str:
    out = _git(repo, "ls-files", "-s", "--", rel).stdout.strip()
    # "<mode> <oid> <stage>\t<path>"
    return out.split()[1]


def _cache_path(w_root: Path) -> Path:
    return w_root / ".cache" / "content-hashes.json"


def _write_cache(w_root: Path, payload: Any) -> Path:
    cache_file = _cache_path(w_root)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, str):
        cache_file.write_text(payload, encoding="utf-8", newline="\n")
    else:
        cache_file.write_text(
            json.dumps(payload, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return cache_file


def _compute_targets(repo: Path, w_root: Path) -> dict[str, str]:
    drift_mod._FILE_HASH_CACHE.clear()
    ws = WorkspaceIndex.build(repo, w_root)
    _master, _count, targets = compute_applies_to_manifest(
        ["src/auth.py"], repo, w_root, workspace_index=ws
    )
    return targets


def test_oid_hit_skips_read_and_dirty_path_bypasses(tmp_path: Path) -> None:
    """AC-6: clean stage-0 cache hit returns cached digest with zero opens; dirty bypasses."""
    repo = tmp_path / "repo"
    w_root = build_oid_wiki(repo)
    oid = _stage0_oid(repo, "src/auth.py")
    expected = compute_file_content_digest(None, content_bytes=AUTH_V1.encode("utf-8"))
    assert expected is not None
    _write_cache(w_root, {"version": 1, "entries": {oid: expected}})

    real_open = builtins.open
    opened: list[str] = []

    def counting_open(file: Any, *args: Any, **kwargs: Any) -> Any:
        opened.append(str(file).replace("\\", "/"))
        return real_open(file, *args, **kwargs)

    drift_mod._FILE_HASH_CACHE.clear()
    ws = WorkspaceIndex.build(repo, w_root)
    with patch("builtins.open", side_effect=counting_open):
        _m, _c, targets = compute_applies_to_manifest(
            ["src/auth.py"], repo, w_root, workspace_index=ws
        )
    assert targets == {"src/auth.py": expected}
    auth_opens = [p for p in opened if p.endswith("src/auth.py")]
    assert auth_opens == [], f"clean cache hit opened the working file: {auth_opens}"

    # Dirty fixture: working-tree bytes differ -> cache bypassed, streaming digest.
    (repo / "src" / "auth.py").write_text(AUTH_V2, encoding="utf-8")
    expected_dirty = compute_file_content_digest(None, content_bytes=AUTH_V2.encode("utf-8"))
    assert expected_dirty is not None and expected_dirty != expected
    opened.clear()
    drift_mod._FILE_HASH_CACHE.clear()
    ws_dirty = WorkspaceIndex.build(repo, w_root)
    with patch("builtins.open", side_effect=counting_open):
        _m2, _c2, targets_dirty = compute_applies_to_manifest(
            ["src/auth.py"], repo, w_root, workspace_index=ws_dirty
        )
    assert targets_dirty == {"src/auth.py": expected_dirty}
    assert [p for p in opened if p.endswith("src/auth.py")], "dirty path must stream-hash the file"


def test_cache_format_and_drift_lock_unchanged(tmp_path: Path) -> None:
    """AC-7: persisted cache matches the pinned v1 format; drift.lock digests cache-independent."""
    repo = tmp_path / "repo"
    w_root = build_oid_wiki(repo)
    oid = _stage0_oid(repo, "src/auth.py")

    with project_context(repo, w_root):
        result = commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _auth_article("Auth login implementation, revised."),
                }
            ],
            wiki_root=w_root,
        )
    assert result["success"] is True

    cache_file = _cache_path(w_root)
    assert cache_file.is_file(), "session_commit must persist the content-hash cache"
    raw = cache_file.read_bytes().decode("utf-8")
    assert raw.endswith("\n") and not raw.endswith("\n\n")
    assert "\r" not in raw
    data = json.loads(raw)
    assert list(data.keys()) == sorted(data.keys())
    assert data["version"] == 1
    assert oid in data["entries"]
    for key, value in data["entries"].items():
        assert _OID_RE.match(key), key
        assert _DIGEST_RE.match(value), value

    lock = load_drift_lock(w_root)
    assert lock is not None
    lock_targets = lock["articles"]["features/auth.md"]["targets"]
    cached_digest = data["entries"][oid]
    assert lock_targets["src/auth.py"] == cached_digest

    # Cache deleted: recomputed targets (and thus lock digests) are identical.
    cache_file.unlink()
    recomputed = _compute_targets(repo, w_root)
    assert recomputed == lock_targets
    assert recomputed["src/auth.py"] == cached_digest


def test_corrupt_cache_entries_discarded(tmp_path: Path) -> None:
    """AC-8: invalid JSON / wrong version / malformed entries discarded without failing."""
    repo = tmp_path / "repo"
    w_root = build_oid_wiki(repo)
    oid = _stage0_oid(repo, "src/auth.py")
    expected = compute_file_content_digest(None, content_bytes=AUTH_V1.encode("utf-8"))
    assert expected is not None

    fixtures: list[Any] = [
        "{not valid json",
        {"version": 99, "entries": {oid: expected}},
        {"version": True, "entries": {oid: expected}},
        {"version": 1.0, "entries": {oid: expected}},
        {"version": 1, "entries": {oid + "\n": expected, oid: expected + "\n"}},
        {"version": 1, "entries": {oid: expected, "not-an-oid": "sha256:zzzz", "a" * 40: "bogus"}},
    ]
    for payload in fixtures:
        cache_file = _write_cache(w_root, payload)
        targets = _compute_targets(repo, w_root)
        assert targets == {"src/auth.py": expected}

        with project_context(repo, w_root):
            result = commit_session(
                writes=[
                    {
                        "path": "features/auth.md",
                        "content": _auth_article("Auth login implementation, revised."),
                    }
                ],
                wiki_root=w_root,
            )
        assert result["success"] is True
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        assert data["version"] == 1
        assert data["entries"][oid] == expected
        assert "not-an-oid" not in data["entries"]
        if isinstance(payload, dict) and payload.get("version") == 1:
            # The valid sibling entry survives repair; malformed one is gone.
            assert "a" * 40 not in data["entries"]


def test_read_only_surfaces_never_write_cache_and_commit_warns(tmp_path: Path) -> None:
    """AC-9: read-only surfaces create no .cache files; unwritable cache warns on commit."""
    from brain79.core.context import get_context
    from brain79.core.lint import collect_wiki_lint_results
    from brain79.core.orient import orient_session
    from brain79.core.stats import compute_stats
    from brain79.core.ci_check import run_ci_check

    repo = tmp_path / "repo"
    w_root = build_oid_wiki(repo)
    assert not (w_root / ".cache").exists()

    def _snapshot(root: Path) -> set[str]:
        return {
            p.relative_to(root).as_posix()
            for p in root.rglob("*")
            if p.is_file() and ".cache" not in p.parts
        }

    before = _snapshot(w_root)
    with project_context(repo, w_root):
        orient_session(wiki_root=w_root)
        compute_stats(project_root=repo, wiki_root=w_root)
        run_ci_check(project_root=repo, wiki_root=w_root)
        collect_wiki_lint_results(w_root)
        get_context("auth login", paths=["src/auth.py"], wiki_root=w_root)
        # Digest computation itself (collector discarded on read-only paths).
        _compute_targets(repo, w_root)
    assert not (w_root / ".cache").exists(), "read-only surfaces must not create cache files"
    assert _snapshot(w_root) == before

    # Second wiki: .cache is a regular file -> persisting commit warns, still succeeds.
    repo2 = tmp_path / "repo2"
    w_root2 = build_oid_wiki(repo2)
    (w_root2 / ".cache").write_text("not a directory", encoding="utf-8")
    with project_context(repo2, w_root2):
        result = commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _auth_article("Auth login implementation, revised."),
                }
            ],
            wiki_root=w_root2,
        )
    assert result["success"] is True
    assert any(
        str(w).startswith("content-hash cache not persisted:") for w in result["warnings"]
    ), result["warnings"]


def test_oid_bypass_symlink_conflict_and_submodule(tmp_path: Path) -> None:
    """F-2: symlinks, conflicted paths, and submodules bypass the OID cache."""
    import os

    repo = tmp_path / "repo"
    w_root = build_oid_wiki(repo)

    # Symlink: blob OID hashes the target string, streaming follows the link.
    # Editing the target must yield a fresh digest, never the seeded stale one.
    (repo / "target.txt").write_text("target v1\n", encoding="utf-8")
    os.symlink("../target.txt", repo / "src" / "link.py")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "symlink fixture")
    link_oid = _stage0_oid(repo, "src/link.py")
    stale = compute_file_content_digest(None, content_bytes=b"target v1\n")
    assert stale is not None
    _write_cache(w_root, {"version": 1, "entries": {link_oid: stale}})
    (repo / "target.txt").write_text("target v2\n", encoding="utf-8")
    fresh_expected = compute_file_content_digest(None, content_bytes=b"target v2\n")
    assert fresh_expected is not None and fresh_expected != stale
    drift_mod._FILE_HASH_CACHE.clear()
    ws = WorkspaceIndex.build(repo, w_root)
    _m, _c, targets = compute_applies_to_manifest(
        ["src/link.py"], repo, w_root, workspace_index=ws
    )
    assert targets == {"src/link.py": fresh_expected}
    assert link_oid not in ws.content_hash_collector

    # Submodule: non-regular stage entry bypasses; digest stays None (parity).
    sub_src = tmp_path / "subsrc"
    sub_src.mkdir()
    _git(sub_src, "init", "-b", "main")
    _git(sub_src, "config", "user.email", "test@example.com")
    _git(sub_src, "config", "user.name", "Test User")
    (sub_src / "mod.py").write_text("MOD = 1\n", encoding="utf-8")
    _git(sub_src, "add", "-A")
    _git(sub_src, "commit", "-m", "submodule source")
    _git(repo, "checkout", "--", ".")
    _git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub_src), "sub")
    _git(repo, "commit", "-q", "-m", "add submodule")
    drift_mod._FILE_HASH_CACHE.clear()
    ws_sub = WorkspaceIndex.build(repo, w_root)
    _m2, _c2, targets_sub = compute_applies_to_manifest(["sub"], repo, w_root, workspace_index=ws_sub)
    # Directory pattern expands to the submodule's file; the submodule commit
    # OID itself (stage mode 160000) is never recorded as a content digest.
    expected_mod = compute_file_content_digest(None, content_bytes=b"MOD = 1\n")
    assert targets_sub == {"sub/mod.py": expected_mod}
    sub_oid = ws_sub.preset_stage0_oid_map.get("sub") if ws_sub.preset_stage0_oid_map else None
    if sub_oid is not None:
        assert sub_oid not in ws_sub.content_hash_collector

    # Conflict: stages 1/2/3 only, no stage-0 entry; working bytes stream-hash.
    (repo / "conflict.txt").write_text("base\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "conflict base")
    _git(repo, "checkout", "-q", "-b", "side-a")
    (repo / "conflict.txt").write_text("side a\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "side a")
    _git(repo, "checkout", "-q", "main")
    (repo / "conflict.txt").write_text("side b\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "side b")
    merge = subprocess.run(
        ["git", "merge", "side-a"], cwd=repo, capture_output=True, text=True
    )
    assert merge.returncode != 0  # expected conflict
    conflict_bytes = (repo / "conflict.txt").read_bytes()
    expected_conflict = compute_file_content_digest(None, content_bytes=conflict_bytes)
    assert expected_conflict is not None
    drift_mod._FILE_HASH_CACHE.clear()
    ws_conf = WorkspaceIndex.build(repo, w_root)
    preset = ws_conf.preset_stage0_oid_map or {}
    assert "conflict.txt" not in preset
    _m3, _c3, targets_conf = compute_applies_to_manifest(
        ["conflict.txt"], repo, w_root, workspace_index=ws_conf
    )
    assert targets_conf == {"conflict.txt": expected_conflict}
    assert ws_conf.content_hash_collector == {}
