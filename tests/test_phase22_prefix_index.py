"""Phase 22 S1 tests: directory-prefix bucket index parity (AC-1, AC-2)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import patch

from brain79.config import project_context
from brain79.core.context import get_wiki_snapshot, rank_context_articles
from brain79.core.drift import WorkspaceIndex, detect_all_drift
from brain79.core.drift import match_applies_to_pattern as _orig_match
from brain79.core.init_project import init_project
from brain79.core.locks import normalize_posix_input, rel_posix
from brain79.core.navigation import regenerate_index_navigation
from conftest import strip_seeded_foundational_articles


def _write(path: Path, text: str = "x = 1\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _wiki_rel(ws: WorkspaceIndex) -> str:
    try:
        return rel_posix(ws.wiki_root, ws.project_root)
    except ValueError:
        return ".brain-79"


def _pre_change_find(ws: WorkspaceIndex, pattern: str) -> list[str]:
    """Pre-change full-scan algorithm, copied as the parity oracle."""
    pat_clean = normalize_posix_input(pattern).lstrip("/")
    if not pat_clean:
        return []
    cur: list[str] = []
    if pat_clean in ws.all_paths:
        cur.append(pat_clean)
    elif "*" not in pat_clean:
        dir_pref = pat_clean if pat_clean.endswith("/") else f"{pat_clean}/"
        for cand in ws.all_paths:
            if cand.startswith(dir_pref):
                cur.append(cand)
        if not cur:
            for cand in ws.all_paths:
                if _orig_match(
                    pat_clean,
                    cand,
                    known_dirs=ws.known_dirs,
                    known_wiki_prefixes=ws.known_wiki_prefixes,
                    wiki_rel_posix=_wiki_rel(ws),
                ):
                    cur.append(cand)
    else:
        for cand in ws.all_paths:
            if _orig_match(
                pat_clean,
                cand,
                known_dirs=ws.known_dirs,
                known_wiki_prefixes=ws.known_wiki_prefixes,
                wiki_rel_posix=_wiki_rel(ws),
            ):
                cur.append(cand)
    return sorted(cur)


def _counted_find(ws: WorkspaceIndex, pattern: str) -> tuple[list[str], list[str]]:
    """Run find_matching_files while recording every matcher candidate."""
    recorded: list[str] = []

    def counting(*args: Any, **kwargs: Any) -> bool:
        recorded.append(str(args[1]))
        return bool(_orig_match(*args, **kwargs))

    with patch("brain79.core.drift.match_applies_to_pattern", side_effect=counting):
        result = ws.find_matching_files([pattern])
    return result, recorded


def _assert_bucket_invariant(ws: WorkspaceIndex) -> None:
    for path in ws.all_paths:
        parts = path.split("/")
        for i in range(1, len(parts)):
            prefix = "/".join(parts[:i])
            assert prefix in ws.paths_by_prefix, prefix
            assert path in ws.paths_by_prefix[prefix], (prefix, path)


def _make_ac1_workspace(root: Path) -> tuple[Path, Path]:
    proj = root / "repo"
    wiki = proj / ".brain-79"
    _write(proj / "src" / "auth" / "a.py")
    _write(proj / "src" / "auth" / "deep" / "b.py")
    _write(proj / "src" / "billing" / "c.py")
    _write(proj / "src" / "top.py")
    _write(wiki / "features" / "auth.md", "# Auth\n")
    _write(wiki / "features" / "sub" / "nested.md", "# Nested\n")
    return proj, wiki


def test_prefix_index_parity_and_candidate_restriction(tmp_path: Path) -> None:
    """AC-1: prefix results equal the pre-change full scan; matcher sees only bucket candidates."""
    proj, wiki = _make_ac1_workspace(tmp_path)

    ws0 = WorkspaceIndex.build(proj, wiki)
    assert ws0.paths_by_prefix["src/auth"] == {"src/auth/a.py", "src/auth/deep/b.py"}
    assert ws0.paths_by_prefix[".brain-79/features"] == {
        ".brain-79/features/auth.md",
        ".brain-79/features/sub/nested.md",
    }
    _assert_bucket_invariant(ws0)

    patterns = [
        "src/auth/**/*.py",
        "src/*.py",
        "**/*.py",
        "*.py",
        "features/*.md",
        "src/billing",
        "docs/*.md",
    ]
    for pat in patterns:
        ws = WorkspaceIndex.build(proj, wiki)  # fresh index: no pattern-cache reuse
        oracle = _pre_change_find(ws, pat)
        result, recorded = _counted_find(ws, pat)
        assert result == oracle, pat
        if pat == "src/auth/**/*.py":
            assert recorded and all(c.startswith("src/auth/") for c in recorded)
            assert set(recorded) == ws.paths_by_prefix["src/auth"]
        elif pat == "src/*.py":
            assert recorded and all(c.startswith("src/") for c in recorded)
            assert not any(c.startswith(".brain-79/") for c in recorded)
            assert set(recorded) == ws.paths_by_prefix["src"]
        elif pat in ("**/*.py", "*.py", "docs/*.md"):
            assert set(recorded) == ws.all_paths
        elif pat == "features/*.md":
            assert recorded and all(c.startswith(".brain-79/features/") for c in recorded)
            assert set(recorded) == ws.paths_by_prefix[".brain-79/features"]
        elif pat == "src/billing":
            assert recorded == []
            assert result == ["src/billing/c.py"]

    # Discriminator: top-level features/ coexists with .brain-79/features/.
    proj2 = tmp_path / "repo2"
    wiki2 = proj2 / ".brain-79"
    _write(proj2 / "features" / "top.md", "# Top\n")
    _write(proj2 / "features" / "sub" / "a.md", "# Top sub\n")
    _write(wiki2 / "features" / "wiki.md", "# Wiki\n")
    _write(wiki2 / "features" / "sub" / "b.md", "# Wiki sub\n")
    _write(proj2 / "src" / "x.py")
    for pat in ("features/*.md", "features/sub", "features/sub/*.md", "features/wiki.md"):
        ws = WorkspaceIndex.build(proj2, wiki2)
        result, recorded = _counted_find(ws, pat)
        assert result == _pre_change_find(ws, pat), pat
        if pat == "features/sub":
            # Pre-change directory fast path wins; matcher never runs.
            assert recorded == []
            assert result == ["features/sub/a.md"]


def test_overlay_paths_bucketed_and_cache_excluded(tmp_path: Path) -> None:
    """AC-2: overlay paths land in buckets; .cache/ paths are invisible to scans."""
    proj = tmp_path / "repo"
    wiki = proj / ".brain-79"
    _write(proj / "src" / "existing.py")
    _write(wiki / "features" / "a.md", "# A\n")
    _write(wiki / ".cache" / "content-hashes.json", "{}\n")
    _write(wiki / ".cache" / "fts5.sqlite3", "derived-state\n")
    _write(proj / "tools" / ".cache" / "gen.txt", "generated\n")

    # Existing merge semantics: a non-wiki overlay key lands under wiki_rel/.
    overlay = {
        "src/new/mod.py": "x = 1\n",
        ".brain-79/.cache/overlay.json": "{}\n",
    }
    ws = WorkspaceIndex.build(proj, wiki, overlay_fs=overlay)

    merged = ".brain-79/src/new/mod.py"
    assert merged in ws.all_paths
    assert merged in ws.paths_by_prefix[".brain-79/src/new"]
    assert merged in ws.paths_by_prefix[".brain-79/src"]
    assert merged in ws.paths_by_prefix[".brain-79"]
    _assert_bucket_invariant(ws)

    cache_prefix = ".brain-79/.cache/"
    assert not any(p.startswith(cache_prefix) for p in ws.all_paths)
    for bucket_paths in ws.paths_by_prefix.values():
        assert not any(p.startswith(cache_prefix) for p in bucket_paths)

    assert ws.find_matching_files([".brain-79/src/new/*.py"]) == [merged]
    assert merged in ws.find_matching_files(["**/src/new/*.py"])
    assert ws.find_matching_files(["**/*.json"]) == []
    assert ws.find_matching_files([".brain-79/.cache/*.json"]) == []
    # Non-wiki .cache/ stays visible: exclusion is wiki-prefix-scoped only.
    assert "tools/.cache/gen.txt" in ws.all_paths
    assert "tools/.cache/gen.txt" in ws.paths_by_prefix["tools/.cache"]
    assert "tools/.cache/gen.txt" in ws.find_matching_files(["tools/**/*.txt"])
    # Parity for the unmerged pattern form: pre-change scan also finds nothing.
    assert ws.find_matching_files(["src/new/*.py"]) == _pre_change_find(ws, "src/new/*.py") == []

    # Git-backed scan: a tracked cache file is still excluded from paths and buckets.
    proj2 = tmp_path / "repo-git"
    wiki2 = proj2 / ".brain-79"
    _write(proj2 / "src" / "tracked.py")
    _write(wiki2 / "features" / "a.md", "# A\n")
    _write(wiki2 / ".cache" / "content-hashes.json", "{}\n")
    _write(proj2 / "tools" / ".cache" / "gen.txt", "generated\n")
    for cmd in (
        ["git", "init"],
        ["git", "config", "user.name", "Test Agent"],
        ["git", "config", "user.email", "agent@brain79.local"],
        ["git", "add", "-A"],
        ["git", "commit", "-m", "Initial commit"],
    ):
        subprocess.run(cmd, cwd=str(proj2), check=True, capture_output=True)

    ws2 = WorkspaceIndex.build(proj2, wiki2)
    assert "src/tracked.py" in ws2.all_paths
    assert not any(p.startswith(cache_prefix) for p in ws2.all_paths)
    for bucket_paths in ws2.paths_by_prefix.values():
        assert not any(p.startswith(cache_prefix) for p in bucket_paths)
    assert ws2.find_matching_files(["**/*.json"]) == []
    assert "tools/.cache/gen.txt" in ws2.all_paths
    assert "tools/.cache/gen.txt" in ws2.find_matching_files(["**/*.txt"])


def test_wiki_cache_invisible_to_context_snapshot_and_drift(tmp_path: Path) -> None:
    """Q-1: planted .brain-79/.cache articles are invisible to context and drift.

    WorkspaceIndex already excludes the wiki cache prefix (AC-2); every other
    article-enumeration surface (context snapshot/ranking, FTS5 entry
    collection via the snapshot, detect_all_drift enumeration) must agree.
    A real features/ article carrying the same term still surfaces, and a
    non-wiki tools/.cache/ file stays visible in the workspace index.
    """
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    _write(repo / "src" / "auth.py", "def login() -> bool:\n    return True\n")
    _write(repo / "tools" / ".cache" / "gen.txt", "generated\n")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    term = "zqxwvplughcache"

    def _article(body_term: str) -> str:
        return (
            "---\n"
            "type: feature\n"
            f"summary: cache probe {body_term}\n"
            "status: shipped\n"
            "version: 0.1.0\n"
            "applies_to:\n"
            "  - src/auth.py\n"
            "last_updated: 2026-12-16\n"
            "---\n\n"
            "# Cache probe\n\n## Overview\n\n"
            f"Body mentions {body_term}.\n\n"
            "[← Back to Index](../INDEX.md)\n"
        )

    with project_context(repo, w_root):
        _write(w_root / "features" / "real.md", _article(term))
        _write(w_root / ".cache" / "evil.md", _article(term))
        _write(w_root / ".cache" / "sub" / "deep.md", _article(term))
        regenerate_index_navigation(w_root, rebuild=True)

        snapshot_rels = {
            p.relative_to(w_root).as_posix() for p in get_wiki_snapshot(wiki_root=w_root)
        }
        assert "features/real.md" in snapshot_rels
        assert not any(rel.startswith(".cache/") for rel in snapshot_rels), snapshot_rels

        ranked_rels = [
            p.relative_to(w_root).as_posix()
            for _score, p, _reasons in rank_context_articles(
                task=term, top_n=10, wiki_root=w_root
            )
        ]
        assert "features/real.md" in ranked_rels, ranked_rels
        assert not any(rel.startswith(".cache/") for rel in ranked_rels), ranked_rels

        drifts = detect_all_drift(wiki_root=w_root, project_root=repo)
        drift_articles = {str(d.get("article_path", "")) for d in drifts}
        assert not any(a.startswith(".cache/") for a in drift_articles), drift_articles

    ws = WorkspaceIndex.build(repo, w_root)
    assert "tools/.cache/gen.txt" in ws.all_paths
    assert not any(p.startswith(".brain-79/.cache/") for p in ws.all_paths)
