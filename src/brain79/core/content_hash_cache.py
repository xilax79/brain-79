"""Git-OID content-hash cache (Phase 22 S3, Capability 3).

Derived state at ``.brain-79/.cache/content-hashes.json`` in the pinned v1
format ``{"version": 1, "entries": {"<oid>": "sha256:<16-hex>"}}`` serialized
with sorted keys, ``indent=2``, LF endings, and one trailing newline. Writes
go to a same-directory temporary file followed by ``os.replace``.

Readers discard corrupt data instead of failing: an unparseable file or a
``version`` other than ``1`` yields no entries, and individual malformed
entries (non-OID key or value outside ``^sha256:[0-9a-f]{16}$``) are dropped
while valid siblings survive (spec R-3.5).

Only ``session_commit`` persists the cache (spec R-3.4/R-3.7); read-only
surfaces may read entries but never create, modify, or delete the file.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile
import uuid

CACHE_FILENAME = "content-hashes.json"
CACHE_VERSION = 1
_OID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_DIGEST_RE = re.compile(r"sha256:[0-9a-f]{16}")


def cache_path_for(wiki_root: Path) -> Path:
    """Return the pinned content-hash cache path under the wiki ``.cache/`` prefix."""
    return wiki_root / ".cache" / CACHE_FILENAME


def load_entries(wiki_root: Path) -> dict[str, str]:
    """Load valid ``oid -> sha256:<16-hex>`` entries, discarding corrupt data.

    Returns ``{}`` when the file is absent, unparseable, not a v1 document,
    or every entry is malformed. Never raises for corrupt cache content.
    """
    cache_file = cache_path_for(wiki_root)
    try:
        raw = cache_file.read_text(encoding="utf-8")
    except OSError:
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    version = data.get("version") if isinstance(data, dict) else None
    if not isinstance(data, dict) or type(version) is not int or version != CACHE_VERSION:
        return {}
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, dict):
        return {}
    entries: dict[str, str] = {}
    for key, value in raw_entries.items():
        if (
            isinstance(key, str)
            and isinstance(value, str)
            and _OID_RE.fullmatch(key)
            and _DIGEST_RE.fullmatch(value)
        ):
            entries[key] = value
    return entries


def store_entries(wiki_root: Path, entries: dict[str, str]) -> None:
    """Persist entries in the pinned v1 format via same-directory temp + ``os.replace``.

    Raises ``OSError`` on failure so the persisting caller can warn while
    still succeeding (spec interface contract).
    """
    cache_file = cache_path_for(wiki_root)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {"version": CACHE_VERSION, "entries": dict(entries)},
        sort_keys=True,
        indent=2,
    ) + "\n"
    tmp_name = f".{CACHE_FILENAME}.tmp.{uuid.uuid4().hex}"
    tmp_path = cache_file.parent / tmp_name
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=str(cache_file.parent),
            prefix=f".{CACHE_FILENAME}.tmp.",
            delete=False,
        ) as fh:
            fh.write(payload)
            tmp_path = Path(fh.name)
        os.replace(tmp_path, cache_file)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
