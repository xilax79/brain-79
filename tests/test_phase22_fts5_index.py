"""Phase 22 S4 tests: SQLite FTS5 BM25 Signal 2 (AC-13..AC-15)."""

from __future__ import annotations

import ast
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

from brain79.config import project_context
from brain79.core.context import get_context, rank_context_articles
from brain79.core.drift import WorkspaceIndex
from brain79.core.init_project import init_project
from brain79.core.navigation import regenerate_index_navigation
from brain79.core.session_commit import commit_session
from conftest import strip_seeded_foundational_articles

DB_REL = ".cache/fts5.sqlite3"
UNIQUE_TERM = "zqxwvplugh"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    )


def _article(
    title: str,
    summary: str,
    body: str,
    *,
    applies_to: list[str] | None = None,
    status: str = "shipped",
    doc_type: str = "feature",
) -> str:
    lines = [
        "---",
        f"type: {doc_type}",
        f"summary: {summary}",
        f"status: {status}",
    ]
    if doc_type == "feature":
        lines.append("version: 0.1.0")
    if applies_to:
        lines.append("applies_to:")
        lines.extend(f"  - {p}" for p in applies_to)
    lines.extend(
        [
            "last_updated: 2026-12-16",
            "---",
            "",
            f"# {title}",
            "",
            "## Overview",
            "",
            body,
            "",
            "[← Back to Index](../INDEX.md)",
            "",
        ]
    )
    return "\n".join(lines)


def _build_wiki(
    repo: Path,
    articles: dict[str, str],
    *,
    extra_files: dict[str, str] | None = None,
    committed_files: dict[str, str] | None = None,
) -> Path:
    """Git repo + initialized wiki with ``articles`` written on disk and committed."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "auth.py").write_text("def login() -> bool:\n    return True\n", encoding="utf-8")
    for rel, content in (committed_files or {}).items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    init_project(repo, install_git_hooks_flag=False)
    w_root = repo / ".brain-79"
    strip_seeded_foundational_articles(w_root)
    with project_context(repo, w_root):
        for rel, content in articles.items():
            target = w_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        regenerate_index_navigation(w_root, rebuild=True)
        for rel, content in (extra_files or {}).items():
            target = w_root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "fts5 fixture wiki")
    return w_root


def _handoff_only_commit(w_root: Path) -> dict[str, Any]:
    # SPEC-202612 S1/C-2: summary-only commit refreshes the FTS5 index.
    return commit_session(
        {"session_summary": "fts5 fixture refresh"},
        wiki_root=w_root,
    )


def _db_path(w_root: Path) -> Path:
    return w_root / DB_REL


def _shape_for(
    ranked: list[tuple[float, Path, list[str]]], root: Path
) -> list[tuple[str, float]]:
    return [
        (p.relative_to(root).as_posix(), round(score, 6)) for score, p, _r in ranked
    ]


def _copy_wiki_without_cache(w_root: Path, dest: Path) -> None:
    """Copy the wiki tree to ``dest``, excluding the root ``.cache/`` prefix."""
    resolved_root = w_root.resolve()

    def _ignore(directory: str, names: list[str]) -> set[str]:
        if Path(directory).resolve() == resolved_root:
            return {n for n in names if n == ".cache"}
        return set()

    shutil.copytree(w_root, dest, ignore=_ignore)


def _tfidf_baseline_shape(repo: Path, w_root: Path, task: str) -> list[tuple[str, float]]:
    """TF-IDF ranking computed on a cache-less copy of the wiki.

    The baseline must never rename the live FTS5 database away and back:
    on Windows the just-closed database file can stay locked
    (``PermissionError: [WinError 32]``) far longer than a short retry
    budget, even though every product connection closes in ``finally``.
    Ranking a copy that excludes ``.cache/`` exercises the same TF-IDF
    fallback (no database present) with identical scores.
    """
    with tempfile.TemporaryDirectory(prefix="brain79-fts5-baseline-") as tmp_dir:
        copy_root = (Path(tmp_dir) / "wiki").resolve()
        _copy_wiki_without_cache(w_root, copy_root)
        with project_context(repo, copy_root):
            ranked = rank_context_articles(task=task, top_n=4, wiki_root=copy_root)
        return _shape_for(ranked, copy_root)


def _rank_rels(ranked: list[tuple[float, Path, list[str]]], w_root: Path) -> list[str]:
    return [p.relative_to(w_root).as_posix() for _s, p, _r in ranked]


def _oracle_bm25_order(w_root: Path, keywords: list[str]) -> list[str]:
    """Independent pinned-shape BM25 ordering straight from the built database."""
    conn = sqlite3.connect(f"file:{_db_path(w_root)}?mode=ro", uri=True)
    try:
        match = " OR ".join('"' + kw.replace('"', '""') + '"' for kw in keywords)
        rows = conn.execute(
            "SELECT path FROM articles WHERE articles MATCH ? "
            "ORDER BY bm25(articles, 0.0, 3.0, 2.0, 2.0, 1.0) ASC, path ASC",
            (match,),
        ).fetchall()
    finally:
        conn.close()
    return [r[0] for r in rows]


def _quokka_wiki(repo: Path) -> Path:
    return _build_wiki(
        repo,
        {
            # Path-matched article: governs src/auth.py, zero keyword hits.
            "features/auth.md": _article(
                "Auth",
                "auth login governance",
                "Auth login implementation notes for the authentication module.",
                applies_to=["src/auth.py"],
            ),
            # Keyword in title (weight 3.0) and once in body.
            "topics/quokka-title.md": _article(
                "Quokka quokka quokka",
                "small marsupial notes",
                "A short note about quokka behavior and habitat.",
                doc_type="topic",
                status="active",
            ),
            # Keyword repeated in body only (weight 1.0).
            "topics/quokka-body.md": _article(
                "Marsupial field notes",
                "field observation log",
                " ".join(["quokka"] * 12) + " marsupial observations from the field.",
                doc_type="topic",
                status="active",
            ),
        },
    )


def test_fts5_bm25_ranking_preserves_signal1_dominance(tmp_path: Path) -> None:
    """AC-13: fresh FTS5 BM25 orders Signal 2; Signal 1 (+100) still ranks first."""
    repo = tmp_path / "repo"
    w_root = _quokka_wiki(repo)

    with project_context(repo, w_root):
        result = commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _article(
                        "Auth",
                        "auth login governance",
                        "Auth login implementation notes, revised for the authentication module.",
                        applies_to=["src/auth.py"],
                    ),
                }
            ],
            wiki_root=w_root,
        )
        assert result["success"] is True
        assert _db_path(w_root).is_file(), "session_commit must build .cache/fts5.sqlite3"

        ranked = rank_context_articles(
            task="quokka handling",
            paths=["src/auth.py"],
            top_n=4,
            wiki_root=w_root,
        )
    rels = _rank_rels(ranked, w_root)
    assert rels[0] == "features/auth.md", rels
    assert ranked[0][0] >= 100.0, ranked[0]

    keyword_only = [r for r in rels if r != "features/auth.md"]
    assert keyword_only == _oracle_bm25_order(w_root, ["quokka"]), keyword_only
    assert set(keyword_only) == {"topics/quokka-title.md", "topics/quokka-body.md"}

    # Hit reasons keep the matched keyword string; BM25 scores are clamped >= 0.
    for score, _p, reasons in ranked[1:]:
        assert score >= 0.0
        assert "quokka" in reasons, reasons

    # Tie-break: two identical keyword-match articles order by ascending path.
    tie_content = _article(
        "Tie quokka",
        "tie summary",
        "quokka tiebreak marker body.",
        doc_type="topic",
        status="active",
    )
    repo_tie = tmp_path / "repo_tie"
    w_tie = _build_wiki(
        repo_tie,
        {"topics/bbb-tie.md": tie_content, "topics/aaa-tie.md": tie_content},
    )
    with project_context(repo_tie, w_tie):
        assert _handoff_only_commit(w_tie)["success"] is True
        tie_ranked = rank_context_articles(task="quokka tiebreak", top_n=4, wiki_root=w_tie)
    tie_rels = _rank_rels(tie_ranked, w_tie)
    assert tie_rels == ["topics/aaa-tie.md", "topics/bbb-tie.md"], tie_rels
    assert tie_ranked[0][0] == tie_ranked[1][0], tie_ranked


def test_fts5_fallback_and_session_commit_refresh(tmp_path: Path) -> None:
    """AC-14: corrupt/missing-fts5/stale index falls back to TF-IDF; commit refreshes."""
    repo = tmp_path / "repo"
    w_root = _quokka_wiki(repo)
    with project_context(repo, w_root):
        result = commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _article(
                        "Auth",
                        "auth login governance",
                        "Auth login implementation notes, revised for the authentication module.",
                        applies_to=["src/auth.py"],
                    ),
                }
            ],
            wiki_root=w_root,
        )
        assert result["success"] is True
    assert _db_path(w_root).is_file()

    def _ranked(task: str) -> list[tuple[float, Path, list[str]]]:
        with project_context(repo, w_root):
            return rank_context_articles(task=task, top_n=4, wiki_root=w_root)

    def _shape(ranked: list[tuple[float, Path, list[str]]]) -> list[tuple[str, float]]:
        return [(rel, round(score, 6)) for rel, (score, _p, _r) in
                zip(_rank_rels(ranked, w_root), ranked)]

    # TF-IDF baseline: ranking on a cache-less copy (database absent),
    # never by renaming the live database file (Windows WinError 32).
    baseline = _tfidf_baseline_shape(repo, w_root, "quokka handling")

    # (a) Corrupt database: same-call TF-IDF fallback, database bytes untouched.
    # Exercised on a cache-less copy with garbage written to its database
    # path, so the live database is never overwritten or renamed.
    garbage = b"this is not a sqlite database at all"
    with tempfile.TemporaryDirectory(prefix="brain79-fts5-corrupt-") as tmp_dir:
        copy_root = (Path(tmp_dir) / "wiki").resolve()
        _copy_wiki_without_cache(w_root, copy_root)
        copy_db = _db_path(copy_root)
        copy_db.parent.mkdir(parents=True, exist_ok=True)
        copy_db.write_bytes(garbage)
        cache_before = sorted(p.name for p in copy_db.parent.iterdir())
        with project_context(repo, copy_root):
            report = get_context("quokka handling", top_n=4, wiki_root=copy_root)
            copy_ranked = rank_context_articles(
                task="quokka handling", top_n=4, wiki_root=copy_root
            )
        assert "topics/quokka-title.md" in report or "topics/quokka-body.md" in report
        assert _shape_for(copy_ranked, copy_root) == baseline
        assert copy_db.read_bytes() == garbage, "read-only fallback must not rewrite the DB"
        assert sorted(p.name for p in copy_db.parent.iterdir()) == cache_before

    # (b) FTS5 unavailable in the sqlite build: same TF-IDF parity.
    import brain79.core.fts_index as fts_mod

    with patch.object(
        fts_mod.sqlite3, "connect", side_effect=sqlite3.OperationalError("no such module: fts5")
    ):
        assert _shape(_ranked("quokka handling")) == baseline

    # (c) Stale: on-disk edit after a fresh build. Read-only ranking must fall
    # back (TF-IDF sees the edit); session_commit then refreshes fingerprints.
    with project_context(repo, w_root):
        assert commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _article(
                        "Auth",
                        "auth login governance",
                        "Auth login implementation notes, refreshed for the authentication module.",
                        applies_to=["src/auth.py"],
                    ),
                }
            ],
            wiki_root=w_root,
        )["success"] is True
    body_path = w_root / "topics" / "quokka-body.md"
    edited = body_path.read_text(encoding="utf-8").replace(
        "marsupial observations from the field.",
        "marsupial observations include zebrafish zebrafish zebrafish sightings.",
    )
    assert "zebrafish" in edited
    body_path.write_text(edited, encoding="utf-8", newline="\n")

    stale_ranked = _ranked("zebrafish sightings")
    assert "topics/quokka-body.md" in _rank_rels(stale_ranked, w_root), _rank_rels(stale_ranked, w_root)

    with project_context(repo, w_root):
        result = commit_session(
            writes=[{"path": "topics/quokka-body.md", "content": edited}],
            wiki_root=w_root,
        )
    assert result["success"] is True

    conn = sqlite3.connect(f"file:{_db_path(w_root)}?mode=ro", uri=True)
    try:
        version = conn.execute(
            "SELECT value FROM meta WHERE key = 'index_version'"
        ).fetchone()
        stat_rows = conn.execute("SELECT path, size, mtime_ns FROM article_stat").fetchall()
    finally:
        conn.close()
    assert version is not None and version[0] == "1"
    expected_stats = set()
    for rel in ("features/auth.md", "topics/quokka-title.md", "topics/quokka-body.md"):
        st = (w_root / rel).stat()
        expected_stats.add((rel, st.st_size, st.st_mtime_ns))
    assert set(stat_rows) == expected_stats, (stat_rows, expected_stats)

    refreshed = _ranked("zebrafish sightings")
    assert _rank_rels(refreshed, w_root)[0] == "topics/quokka-body.md"
    assert "zebrafish" in refreshed[0][2], refreshed[0]

    # Staleness triggers (exact-set freshness): mtime_ns-only change, article
    # added, and article removed must each fall back to TF-IDF on read.
    def _absent_baseline(task: str) -> list[tuple[str, float]]:
        return _tfidf_baseline_shape(repo, w_root, task)

    fresh_shape = _shape(_ranked("quokka handling"))
    baseline_shape = _absent_baseline("quokka handling")
    assert fresh_shape != baseline_shape, "fixture must separate BM25 from TF-IDF"

    # mtime_ns-only change (same bytes, same size): stale -> TF-IDF baseline.
    st = body_path.stat()
    os.utime(body_path, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
    assert _shape(_ranked("quokka handling")) == baseline_shape

    # Article added on disk only: fallback must surface the unindexed article.
    added_path = w_root / "topics" / "zebrafish-new.md"
    added_path.write_text(
        _article(
            "Zebrafish sightings",
            "unindexed sighting log",
            "zebrafish zebrafish zebrafish reported near the creek banks.",
            doc_type="topic",
            status="active",
        ),
        encoding="utf-8",
        newline="\n",
    )
    added_ranked = _ranked("zebrafish sightings")
    assert "topics/zebrafish-new.md" in _rank_rels(added_ranked, w_root), _rank_rels(added_ranked, w_root)
    assert _shape(added_ranked) == _absent_baseline("zebrafish sightings")

    # Article removed on disk: fallback ranking drops it entirely.
    removed_path = w_root / "topics" / "quokka-title.md"
    removed_content = removed_path.read_text(encoding="utf-8")
    removed_path.unlink()
    removed_ranked = _ranked("quokka handling")
    assert "topics/quokka-title.md" not in _rank_rels(removed_ranked, w_root)
    assert _shape(removed_ranked) == _absent_baseline("quokka handling")

    # Refresh again: restore the removed article, commit, fingerprints resync.
    removed_path.write_text(removed_content, encoding="utf-8", newline="\n")
    with project_context(repo, w_root):
        assert commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _article(
                        "Auth",
                        "auth login governance",
                        "Auth login implementation notes, final refresh for the authentication module.",
                        applies_to=["src/auth.py"],
                    ),
                }
            ],
            wiki_root=w_root,
        )["success"] is True
    conn = sqlite3.connect(f"file:{_db_path(w_root)}?mode=ro", uri=True)
    try:
        stat_rows = conn.execute("SELECT path, size, mtime_ns FROM article_stat").fetchall()
    finally:
        conn.close()
    expected_stats = set()
    for rel in (
        "features/auth.md",
        "topics/quokka-body.md",
        "topics/quokka-title.md",
        "topics/zebrafish-new.md",
    ):
        st2 = (w_root / rel).stat()
        expected_stats.add((rel, st2.st_size, st2.st_mtime_ns))
    assert set(stat_rows) == expected_stats, (stat_rows, expected_stats)

    # Locked database: an exclusive writer lock yields TF-IDF parity.
    lock_conn = sqlite3.connect(str(_db_path(w_root)), timeout=5)
    try:
        lock_conn.execute("BEGIN EXCLUSIVE")
        lock_conn.execute("UPDATE meta SET value = value WHERE key = 'index_version'")
        assert _shape(_ranked("quokka handling")) == _absent_baseline("quokka handling")
    finally:
        lock_conn.rollback()
        lock_conn.close()

    # WAL-format database: a read-only call must create no -shm/-wal sidecars
    # and leave .cache bytes/mtimes byte-identical (F-1 zero-write contract).
    wal_conn = sqlite3.connect(str(_db_path(w_root)))
    try:
        mode_row = wal_conn.execute("PRAGMA journal_mode=WAL").fetchone()
        assert mode_row is not None and str(mode_row[0]).lower() == "wal"
    finally:
        wal_conn.close()
    wal_header = _db_path(w_root).read_bytes()[:20]
    assert wal_header[18] == 2 or wal_header[19] == 2, wal_header[18:20]
    wal_baseline = _absent_baseline("quokka handling")
    wal_cache_before = {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns)
        for p in sorted((w_root / ".cache").iterdir())
        if p.is_file()
    }
    with project_context(repo, w_root):
        wal_report = get_context("quokka handling", top_n=4, wiki_root=w_root)
    assert "topics/quokka" in wal_report
    assert _shape(_ranked("quokka handling")) == wal_baseline
    wal_cache_after = {
        p.name: (p.read_bytes(), p.stat().st_mtime_ns)
        for p in sorted((w_root / ".cache").iterdir())
        if p.is_file()
    }
    assert wal_cache_after == wal_cache_before
    assert not any(name.endswith(("-shm", "-wal")) for name in wal_cache_after), wal_cache_after.keys()

    # .cache as a regular file: commit succeeds with the pinned FTS5 warning.
    repo_cf = tmp_path / "repo_cachefile"
    w_cf = _quokka_wiki(repo_cf)
    (w_cf / ".cache").write_text("not a directory", encoding="utf-8")
    with project_context(repo_cf, w_cf):
        result_cf = commit_session(
            writes=[
                {
                    "path": "features/auth.md",
                    "content": _article(
                        "Auth",
                        "auth login governance",
                        "Auth login implementation notes, revised for the authentication module.",
                        applies_to=["src/auth.py"],
                    ),
                }
            ],
            wiki_root=w_cf,
        )
    assert result_cf["success"] is True
    assert any(
        str(x).startswith("fts5 index not refreshed:") for x in result_cf["warnings"]
    ), result_cf["warnings"]


def test_fts5_stdlib_only_and_inactive_excluded(tmp_path: Path) -> None:
    """AC-15: derived stdlib state; inactive/index/SCHEMA excluded at build time."""
    repo_root = Path(__file__).resolve().parents[1]
    pyproject = repo_root / "pyproject.toml"

    repo = tmp_path / "repo"
    w_root = _build_wiki(
        repo,
        {
            "features/active.md": _article(
                "Active",
                "active governance",
                f"Active article mentioning {UNIQUE_TERM} once.",
                applies_to=["src/auth.py"],
            ),
            "features/old.md": _article(
                "Old",
                "retired governance",
                f"Deprecated article mentioning {UNIQUE_TERM} repeatedly {UNIQUE_TERM} {UNIQUE_TERM}.",
                status="deprecated",
                applies_to=["src/auth.py"],
            ),
        },
        extra_files={
            "topics/INDEX.md": f"# Topics index\n\nIndex mentioning {UNIQUE_TERM}.\n",
        },
    )
    # SCHEMA.md keeps its pinned frontmatter; the unique term lives in its body.
    schema_path = w_root / "SCHEMA.md"
    assert schema_path.is_file()
    schema_path.write_text(
        schema_path.read_text(encoding="utf-8") + f"\nSchema body mentioning {UNIQUE_TERM}.\n",
        encoding="utf-8",
        newline="\n",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "schema and index fixtures")

    with project_context(repo, w_root):
        result = _handoff_only_commit(w_root)
    assert result["success"] is True
    assert _db_path(w_root).is_file(), "session_commit must build the FTS5 index"

    conn = sqlite3.connect(f"file:{_db_path(w_root)}?mode=ro", uri=True)
    try:
        hits = [
            r[0]
            for r in conn.execute(
                "SELECT path FROM articles WHERE articles MATCH ?", (f'"{UNIQUE_TERM}"',)
            ).fetchall()
        ]
        all_paths = [r[0] for r in conn.execute("SELECT path FROM articles").fetchall()]
    finally:
        conn.close()
    assert hits == ["features/active.md"], hits
    for excluded in ("features/old.md", "SCHEMA.md", "topics/INDEX.md"):
        assert excluded not in all_paths, all_paths

    # Derived state: ignored by git via the committed wiki gitignore
    # (.cache/ entry) while the DB exists on disk.
    status = _git(repo, "status", "--porcelain", "--untracked-files=all").stdout
    assert ".brain-79/.cache/fts5.sqlite3" not in status.replace("\\", "/"), status
    assert _db_path(w_root).is_file()

    # TF-IDF fallback deprioritizes (does not exclude) the inactive article.
    _db_path(w_root).unlink()
    with project_context(repo, w_root):
        ranked = rank_context_articles(task=UNIQUE_TERM, top_n=4, wiki_root=w_root)
    assert "features/old.md" in _rank_rels(ranked, w_root), _rank_rels(ranked, w_root)
    with project_context(repo, w_root):
        _handoff_only_commit(w_root)
    nm = WorkspaceIndex.build(repo, w_root)
    assert not any(".cache/" in p.replace("\\", "/") for p in nm.all_paths), nm.all_paths

    # Stdlib-only module imports and untouched dependency lists.
    fts_source = (repo_root / "src" / "brain79" / "core" / "fts_index.py").read_text(encoding="utf-8")
    tree = ast.parse(fts_source)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    non_stdlib = imported - set(sys.stdlib_module_names)
    assert not non_stdlib, f"fts_index.py must import only the standard library: {non_stdlib}"
    import tomllib

    pyproject_data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert pyproject_data["project"]["dependencies"] == [
        "fastmcp>=2.0.0",
        "filelock>=3.32.2",
        "pyyaml>=6.0.0",
    ]
    assert pyproject_data["project"]["optional-dependencies"]["polyglot"] == [
        "tree-sitter>=0.25,<0.26",
        "tree-sitter-bash>=0.23.0",
        "tree-sitter-c-sharp>=0.23.0",
        "tree-sitter-go>=0.23.0",
        "tree-sitter-java>=0.23.0",
        "tree-sitter-javascript>=0.23.0",
        "tree-sitter-php>=0.23.0",
        "tree-sitter-ruby>=0.23.0",
        "tree-sitter-rust>=0.23.0",
        "tree-sitter-typescript>=0.23.0",
    ]


def test_fts5_index_excludes_wiki_cache_articles(tmp_path: Path) -> None:
    """Q-1: planted .brain-79/.cache articles never enter the FTS5 index or ranking.

    The snapshot feeding _collect_fts_entries must exclude the wiki cache
    prefix exactly like the WorkspaceIndex does; a real article carrying the
    same unique term still indexes and ranks (negative control).
    """
    repo = tmp_path / "repo"
    term = "cacheevilunique"
    w_root = _build_wiki(repo, {
        "features/real.md": _article(
            "Real cache control", f"real article {term}",
            f"Body mentions {term} for the real article.",
            applies_to=["src/auth.py"],
        ),
    })
    evil = _article(
        "Evil cache", f"evil article {term}",
        f"Body mentions {term} for the evil article.",
        applies_to=["src/auth.py"],
    )
    (w_root / ".cache").mkdir(parents=True, exist_ok=True)
    (w_root / ".cache" / "evil.md").write_text(evil, encoding="utf-8")
    (w_root / ".cache" / "sub").mkdir(parents=True, exist_ok=True)
    (w_root / ".cache" / "sub" / "deep.md").write_text(evil, encoding="utf-8")
    with project_context(repo, w_root):
        result = _handoff_only_commit(w_root)
    assert result["success"] is True
    conn = sqlite3.connect(f"file:{_db_path(w_root)}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT path FROM articles WHERE articles MATCH ?", (f'"{term}"',)
        ).fetchall()
        stat_rows = conn.execute("SELECT path FROM article_stat").fetchall()
    finally:
        conn.close()
    matched_paths = [r[0] for r in rows]
    assert matched_paths == ["features/real.md"], matched_paths
    assert not any(p.startswith(".cache/") for p, in stat_rows), stat_rows
    with project_context(repo, w_root):
        ranked = rank_context_articles(task=term, top_n=10, wiki_root=w_root)
    ranked_rels = _rank_rels(ranked, w_root)
    assert "features/real.md" in ranked_rels, ranked_rels
    assert not any(rel.startswith(".cache/") for rel in ranked_rels), ranked_rels
