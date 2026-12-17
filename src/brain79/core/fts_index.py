"""SQLite FTS5 lexical index for Signal 2 context ranking (Phase 22 S4).

Derived state at ``.brain-79/.cache/fts5.sqlite3``, excluded from brain79
scans in code (Capability 1). The database is built with the standard
library ``sqlite3`` module only; this module imports nothing outside the
standard library. Entry collection (frontmatter parsing, registry fields)
lives in ``context.py`` and feeds plain tuples into :func:`build_index`.

Pinned schema (spec interface contract):

- ``articles``: virtual table ``USING fts5(path UNINDEXED, title, headings,
  summary, body, tokenize = 'porter unicode61')``
- ``article_stat(path TEXT PRIMARY KEY, size INTEGER NOT NULL,
  mtime_ns INTEGER NOT NULL)`` — rebuild fingerprints
- ``meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)`` carrying
  ``index_version = "1"``

Readers never write: queries open the database read-only and return
``None`` on any unavailability (missing file, FTS5 absent from the sqlite3
build, corrupt or locked database, wrong ``index_version``, or a stale
exact fingerprint set), so the caller falls back to TF-IDF in the same
call. Only ``session_commit`` builds the index, via a same-directory
temporary file followed by ``os.replace``.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3
import tempfile
from urllib.parse import quote

DB_FILENAME = "fts5.sqlite3"
INDEX_VERSION = "1"
COLUMN_WEIGHTS: tuple[float, float, float, float, float] = (0.0, 3.0, 2.0, 2.0, 1.0)

_CREATE_ARTICLES_SQL = (
    "CREATE VIRTUAL TABLE articles USING fts5("
    "path UNINDEXED, title, headings, summary, body, "
    "tokenize = 'porter unicode61')"
)
_CREATE_STAT_SQL = (
    "CREATE TABLE article_stat("
    "path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL)"
)
_CREATE_META_SQL = "CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"
_BM25_SQL = "bm25(articles, 0.0, 3.0, 2.0, 2.0, 1.0)"


@dataclass(frozen=True)
class FtsEntry:
    """One indexed article: fingerprint plus the four FTS5 text columns."""

    path: str
    size: int
    mtime_ns: int
    title: str
    headings: str
    summary: str
    body: str


def db_path_for(wiki_root: Path) -> Path:
    """Return the pinned FTS5 database path under the wiki ``.cache/`` prefix."""
    return wiki_root / ".cache" / DB_FILENAME


def _phrase(keyword: str) -> str:
    return '"' + keyword.replace('"', '""') + '"'


def build_index(wiki_root: Path, entries: list[FtsEntry]) -> None:
    """Rebuild the FTS5 database from ``entries`` via temp file + ``os.replace``.

    Raises ``OSError`` on failure (sqlite errors are wrapped) so the sole
    persisting caller, ``session_commit``, can warn while still succeeding.
    """
    db_file = db_path_for(wiki_root)
    cache_dir = db_file.parent
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            dir=str(cache_dir), prefix=f".{DB_FILENAME}.tmp.", suffix=".db"
        )
        os.close(fd)
        tmp_path = Path(tmp_name)
        conn = sqlite3.connect(str(tmp_path))
        try:
            conn.execute(_CREATE_ARTICLES_SQL)
            conn.execute(_CREATE_STAT_SQL)
            conn.execute(_CREATE_META_SQL)
            conn.executemany(
                "INSERT INTO articles(path, title, headings, summary, body)"
                " VALUES (?, ?, ?, ?, ?)",
                [
                    (e.path, e.title, e.headings, e.summary, e.body)
                    for e in sorted(entries, key=lambda e: e.path)
                ],
            )
            conn.executemany(
                "INSERT INTO article_stat(path, size, mtime_ns) VALUES (?, ?, ?)",
                [(e.path, e.size, e.mtime_ns) for e in entries],
            )
            conn.execute(
                "INSERT INTO meta(key, value) VALUES ('index_version', ?)",
                (INDEX_VERSION,),
            )
            conn.commit()
        finally:
            conn.close()
        os.replace(tmp_path, db_file)
        tmp_path = None
    except sqlite3.Error as exc:
        raise OSError(f"fts5 build failed: {exc}") from exc
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def query_bm25(
    wiki_root: Path,
    keywords: list[str],
    expected_fingerprints: set[tuple[str, int, int]],
) -> list[tuple[str, float, list[str]]] | None:
    """Rank ``keywords`` by pinned BM25 over a fresh index, or return ``None``.

    Returns ``[(path, score, matched_keywords)]`` ordered by BM25 ascending
    then path ascending, where ``score`` is the negated BM25 value clamped
    at ``0.0``. Returns ``None`` — the TF-IDF fallback signal — when the
    database is missing, FTS5 is unavailable, the database is corrupt or
    locked, ``index_version`` is not ``"1"``, or the stored fingerprint set
    differs from ``expected_fingerprints`` (exact-set staleness check).
    Never raises for database problems and never writes to the database.
    """
    if not keywords:
        return None
    db_file = db_path_for(wiki_root)
    if not db_file.is_file():
        return None
    # WAL-format databases (header bytes 18/19 == 2) would make even a
    # mode=ro open create -shm/-wal sidecars, violating the read-only
    # zero-.cache-writes contract; treat them as unavailable (fallback).
    try:
        with db_file.open("rb") as fh:
            header = fh.read(20)
    except OSError:
        return None
    if len(header) >= 20 and (header[18] == 2 or header[19] == 2):
        return None
    uri = "file:" + quote(str(db_file)) + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True, timeout=0.25)
        try:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'index_version'"
            ).fetchone()
            if row is None or row[0] != INDEX_VERSION:
                return None
            stat_rows = conn.execute(
                "SELECT path, size, mtime_ns FROM article_stat"
            ).fetchall()
            stored = {(str(p), int(s), int(m)) for p, s, m in stat_rows}
            if stored != expected_fingerprints:
                return None
            match_expr = " OR ".join(_phrase(kw) for kw in keywords)
            rows = conn.execute(
                f"SELECT path, {_BM25_SQL} AS rank FROM articles"
                " WHERE articles MATCH ? ORDER BY rank ASC, path ASC",
                (match_expr,),
            ).fetchall()
            if not rows:
                return []
            matched: dict[str, list[str]] = {str(p): [] for p, _r in rows}
            for kw in keywords:
                probe = conn.execute(
                    "SELECT path FROM articles WHERE articles MATCH ?",
                    (_phrase(kw),),
                ).fetchall()
                for (probe_path,) in probe:
                    key = str(probe_path)
                    if key in matched and kw not in matched[key]:
                        matched[key].append(kw)
            return [
                (str(path), max(0.0, -float(rank)), matched.get(str(path), []))
                for path, rank in rows
            ]
        finally:
            conn.close()
    except (sqlite3.Error, ValueError, OverflowError):
        return None

