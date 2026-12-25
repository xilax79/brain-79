from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any
import uuid

import filelock

from brain79.core.locks import (
    acquire_wiki_lock,
    atomic_replace_with_retry,
    cleanup_legacy_inline_locks,
    create_temp_path,
    normalize_wiki_rel_path,
)

REGISTRY_FILENAME = ".navigation_registry.json"
DEFAULT_SECTION_SHARD_THRESHOLD = 120

_INDEX_PATH_RE = re.compile(
    r"^(?:INDEX\.md|(?!(?:_raw|handoffs|\.)[^/]*/)[^/]+/INDEX(?:-[0-9a-f])?\.md)$"
)

_SECTION_DESCRIPTIONS: dict[str, str] = {
    "architecture": "system architecture, invariants, and design structure",
    "changelog": "release notes and milestone history",
    "decisions": "architecture decision records (ADRs)",
    "features": "feature specifications and operational guides",
    "product": "product vision, overview, and domain scope",
    "topics": "research topics, analyses, and domain notes",
}


def is_wiki_cache_path(rel_path: str | Path) -> bool:
    """Return True iff a wiki-relative path lives under a `.cache/` derived-state directory.

    The wiki `.cache/` prefix holds derived caches (content-hash JSON, FTS5
    database, planted QA probes) and is never article content, on any
    enumeration surface. Project-relative paths outside the wiki (for
    example `tools/.cache/gen.txt`) are not wiki-relative and stay visible
    to workspace scans; callers pass wiki-relative paths only.
    """
    norm = normalize_wiki_rel_path(str(rel_path)).lstrip("/")
    return ".cache" in norm.split("/")


def is_index_path(rel_path: str | Path) -> bool:
    """Return True iff rel_path is a canonical root, section, or hex-sharded index file."""
    norm = normalize_wiki_rel_path(str(rel_path)).lstrip("/")
    while norm.startswith("./"):
        norm = norm[2:]
    if not norm or ".." in norm.split("/"):
        return False
    return bool(_INDEX_PATH_RE.match(norm))


def get_effective_shard_threshold(wiki_root: Path | None = None) -> int:
    """Return the section article threshold above which hex sharding activates."""
    from brain79.core.validation import get_index_max_lines

    max_lines = get_index_max_lines(wiki_root)
    return min(DEFAULT_SECTION_SHARD_THRESHOLD, max(16, max_lines - 20))


def _get_lock(wiki_root: Path) -> filelock.FileLock:
    return acquire_wiki_lock(wiki_root, REGISTRY_FILENAME, timeout=5.0)


_EXCLUDED_SCAN_DIRS: frozenset[str] = frozenset({"_raw", ".locks", "handoffs", ".cache"})
_EXCLUDED_SCAN_FILES: frozenset[str] = frozenset({"INDEX.md", "SCHEMA.md"})


def _scan_indexable_md_files(wiki_root: Path) -> list[tuple[str, Path]]:
    """Return sorted (rel_posix_path, abs_path) pairs for all indexable .md files (followlinks=False)."""
    if not wiki_root.is_dir():
        return []
    found: list[tuple[str, Path]] = []
    for dirpath, dirnames, filenames in os.walk(wiki_root, followlinks=False):
        rel_dir = Path(dirpath).relative_to(wiki_root)
        # Prune excluded top-level directories
        if not rel_dir.parts:
            dirnames[:] = sorted(d for d in dirnames if d not in _EXCLUDED_SCAN_DIRS)
        else:
            dirnames[:] = sorted(dirnames)
        for fname in sorted(filenames):
            if not fname.endswith(".md"):
                continue
            full_path = Path(dirpath) / fname
            if full_path.is_symlink():
                continue
            rel_posix_path = full_path.relative_to(wiki_root).as_posix()
            if rel_posix_path in _EXCLUDED_SCAN_FILES or is_index_path(rel_posix_path):
                continue
            found.append((rel_posix_path, full_path))
    found.sort(key=lambda item: item[0])
    return found


def _build_registry_from_disk(wiki_root: Path) -> dict[str, Any]:
    """Scan indexable .md files on disk and construct a deterministic navigation registry dict."""
    articles: list[dict[str, Any]] = []
    now_iso = datetime.now(UTC).isoformat()

    for rel_path, full_path in _scan_indexable_md_files(wiki_root):
        try:
            content = full_path.read_text(encoding="utf-8")
        except OSError:
            continue

        title, summary = extract_title_and_summary(content)
        try:
            graph_meta = extract_graph_metadata(content, rel_path=rel_path)
        except Exception:
            graph_meta = {}

        parts = Path(rel_path).parts
        section = parts[0].strip().lower() if len(parts) > 1 else "root"
        if not section:
            section = "root"

        entry: dict[str, Any] = {
            "path": rel_path,
            "title": title or rel_path,
            "summary": summary,
            "section": section,
            "registered_at": now_iso,
        }
        if graph_meta.get("applies_to"):
            entry["applies_to"] = graph_meta["applies_to"]
        if graph_meta.get("related"):
            entry["related"] = graph_meta["related"]
        if graph_meta.get("supersedes"):
            entry["supersedes"] = graph_meta["supersedes"]
        if graph_meta.get("outgoing_links"):
            entry["outgoing_links"] = graph_meta["outgoing_links"]

        articles.append(entry)

    articles.sort(key=lambda a: str(a.get("path", "")))
    return {"articles": articles}


def rebuild_navigation_registry(wiki_root: Path, *, persist: bool = True) -> dict[str, Any]:
    """Deterministically rebuild .navigation_registry.json from Markdown files on disk.

    Scans .md files excluding _raw/, .locks/, handoffs/, INDEX.md, SCHEMA.md (followlinks=False),
    sorts by path ascending, and atomically persists under _registry.lock when persist=True.
    Gracefully returns the in-memory registry on read-only filesystems (PermissionError/OSError).
    """
    registry = _build_registry_from_disk(wiki_root)
    if persist:
        try:
            lock = _get_lock(wiki_root)
            with lock:
                _save_registry_unlocked(wiki_root, registry)
        except (PermissionError, OSError):
            pass
    return registry


def load_registry(wiki_root: Path, *, persist: bool = False) -> dict[str, Any]:
    """Load navigation registry, auto-rebuilding from disk if missing, corrupt, or out of sync."""
    registry_path = wiki_root / REGISTRY_FILENAME
    on_disk_items = _scan_indexable_md_files(wiki_root)
    on_disk_paths = {rel_path for rel_path, _ in on_disk_items}

    if registry_path.exists():
        try:
            data = json.loads(registry_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "articles" in data and isinstance(data["articles"], list):
                if not on_disk_items:
                    return data
                cached_paths = {
                    str(a.get("path", ""))
                    for a in data["articles"]
                    if isinstance(a, dict) and a.get("path")
                }
                if cached_paths == on_disk_paths and len(cached_paths) == len(data["articles"]):
                    return data
        except (OSError, json.JSONDecodeError):
            pass

    if on_disk_items:
        return rebuild_navigation_registry(wiki_root, persist=persist)
    return {"articles": []}


def _save_registry_unlocked(wiki_root: Path, registry: dict[str, Any]) -> None:
    """Atomic write of registry (expects lock already held)."""
    registry_path = wiki_root / REGISTRY_FILENAME
    tmp_path = create_temp_path(registry_path)
    try:
        tmp_path.write_text(json.dumps(registry, indent=2), encoding="utf-8", newline="\n")
        atomic_replace_with_retry(tmp_path, registry_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def extract_graph_metadata(content: str, rel_path: str | None = None) -> dict[str, Any]:
    """Extract applies_to, related, and outgoing markdown links from article content.

    If rel_path is provided, relative Markdown links (e.g. `../decisions/adr-001.md`)
    are normalized relative to the article's parent directory, producing clean wiki-root relative paths.
    """
    import posixpath
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.lint import _extract_raw_link_targets

    meta, body = parse_frontmatter(content)
    meta = meta or {}

    applies_to_val = meta.get("applies_to", [])
    if isinstance(applies_to_val, str):
        applies_to = [applies_to_val]
    elif isinstance(applies_to_val, list):
        applies_to = [str(x) for x in applies_to_val if x]
    else:
        applies_to = []

    related_val = meta.get("related", [])
    if isinstance(related_val, str):
        related = [related_val]
    elif isinstance(related_val, list):
        related = [str(x) for x in related_val if x]
    else:
        related = []

    supersedes_val = meta.get("supersedes", [])
    if isinstance(supersedes_val, str):
        supersedes = [supersedes_val]
    elif isinstance(supersedes_val, list):
        supersedes = [str(x) for x in supersedes_val if x]
    else:
        supersedes = []

    # Outgoing markdown links
    raw_targets = _extract_raw_link_targets(body or content)
    outgoing_links: list[str] = []
    parent_dir = posixpath.dirname(rel_path.replace("\\", "/")) if rel_path else ""

    for raw in raw_targets:
        if "://" in raw or raw.startswith(("#", "mailto:", "//")):
            continue
        cleaned = raw.split("#", 1)[0].strip()
        if cleaned.endswith(".md"):
            # If target begins with a known top-level wiki directory or is already relative to root,
            # or if it begins with ../, resolve accurately
            if parent_dir and not cleaned.startswith("/"):
                # If cleaned is something like "../decisions/adr-001.md"
                joined = posixpath.normpath(posixpath.join(parent_dir, cleaned))
                # If user wrote "decisions/adr-001.md" directly from subfolder, check if it already targets a top-level folder
                top_level_dirs = {"product", "architecture", "features", "decisions", "changelog", "context", "topics", "log", "_raw"}
                first_part = cleaned.split("/", 1)[0]
                if first_part in top_level_dirs and not cleaned.startswith("../"):
                    normalized = posixpath.normpath(cleaned)
                else:
                    normalized = joined
            else:
                normalized = posixpath.normpath(cleaned.lstrip("/"))

            # Avoid resolving outside wiki root
            if not normalized.startswith("..") and normalized not in outgoing_links:
                outgoing_links.append(normalized)

    return {
        "applies_to": applies_to,
        "related": related,
        "supersedes": supersedes,
        "outgoing_links": outgoing_links,
    }


def register_article(
    wiki_root: Path,
    path: str,
    title: str,
    summary: str,
    section: str,
    graph_meta: dict[str, Any] | None = None,
) -> None:
    """Add or update article in navigation registry (thread-safe and atomic)."""
    if not path or not path.strip():
        raise ValueError(f"Invalid path for navigation registry: {path}")

    p = Path(path)
    if ".." in p.parts or path.startswith("/") or p.is_absolute():
        raise ValueError(f"Invalid path for navigation registry: {path}")

    # Normalize section key to lowercase (R-1.1)
    norm_section = (section or "root").strip().lower() or "root"

    # Exclude handoffs from navigation registry
    if path.startswith("handoffs/") or norm_section == "handoffs":
        return

    graph_meta = graph_meta or {}
    applies_to = graph_meta.get("applies_to", [])
    related = graph_meta.get("related", [])
    supersedes = graph_meta.get("supersedes", [])
    outgoing_links = graph_meta.get("outgoing_links", [])

    lock = _get_lock(wiki_root)
    with lock:
        registry = load_registry(wiki_root)
        articles = registry.get("articles", [])

        # Avoid updating registered_at if content metadata has not changed and on-disk registry is already in sync
        existing = next((a for a in articles if a.get("path") == path), None)
        registry_file = wiki_root / REGISTRY_FILENAME
        disk_in_sync = False
        if registry_file.is_file() and existing is not None:
            try:
                disk_data = json.loads(registry_file.read_text(encoding="utf-8"))
                disk_articles = disk_data.get("articles", []) if isinstance(disk_data, dict) else []
                disk_paths = {a.get("path") for a in disk_articles if isinstance(a, dict) and a.get("path")}
                mem_paths = {a.get("path") for a in articles if isinstance(a, dict) and a.get("path")}
                disk_in_sync = len(disk_articles) == len(articles) and disk_paths == mem_paths
            except (OSError, json.JSONDecodeError):
                disk_in_sync = False
        if (
            disk_in_sync
            and existing is not None
            and existing.get("title") == (title or path)
            and existing.get("summary") == summary
            and existing.get("section") == norm_section
            and existing.get("applies_to", []) == applies_to
            and existing.get("related", []) == related
            and existing.get("supersedes", []) == supersedes
            and existing.get("outgoing_links", []) == outgoing_links
        ):
            return

        registry["articles"] = [a for a in articles if a.get("path") != path]
        entry: dict[str, Any] = {
            "path": path,
            "title": title or path,
            "summary": summary,
            "section": norm_section,
            "registered_at": datetime.now(UTC).isoformat(),
        }
        if applies_to:
            entry["applies_to"] = applies_to
        if related:
            entry["related"] = related
        if supersedes:
            entry["supersedes"] = supersedes
        if outgoing_links:
            entry["outgoing_links"] = outgoing_links

        registry["articles"].append(entry)
        _save_registry_unlocked(wiki_root, registry)


def unregister_article(wiki_root: Path, path: str) -> None:
    """Remove article from registry (thread-safe and atomic)."""
    lock = _get_lock(wiki_root)
    with lock:
        registry = load_registry(wiki_root)
        registry["articles"] = [a for a in registry.get("articles", []) if a.get("path") != path]
        _save_registry_unlocked(wiki_root, registry)


def extract_title_and_summary(content: str) -> tuple[str, str]:
    """Extract first H1 as title and summary from frontmatter or lead paragraph."""
    working_content = content
    summary = ""
    title = ""

    # 1. Try to extract summary and title from frontmatter if present
    if working_content.startswith("---\n") or working_content == "---":
        try:
            from brain79.core.frontmatter import parse_frontmatter
            meta, body = parse_frontmatter(working_content)
            if meta and meta.get("summary"):
                s = " ".join(str(meta["summary"]).strip().strip('"\'').split())
                if s:
                    summary = s
            if meta and meta.get("title") and not title:
                t = str(meta["title"]).strip()
                if t:
                    title = t
            working_content = body
        except Exception:
            # Fallback to manual split if frontmatter parsing fails
            end_idx = working_content.find("\n---\n", 4)
            if end_idx != -1:
                working_content = working_content[end_idx + 5:]

    lines = working_content.split("\n")
    after_h1 = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# ") and not title:
            title = stripped[2:].strip()
            after_h1 = True
            continue

        # If summary was already extracted from frontmatter, only title was needed
        if summary:
            if title:
                break
            continue

        if after_h1:
            # Stop if we hit a subheading before finding a lead paragraph
            if stripped.startswith("## ") or stripped.startswith("### "):
                break
            # Skip empty lines, blockquotes, list items, code fences
            if (
                not stripped
                or stripped.startswith("#")
                or stripped.startswith(">")
                or stripped.startswith("- ")
                or stripped.startswith("* ")
                or stripped.startswith("1. ")
                or stripped.startswith("```")
                or stripped.startswith("~~~")
            ):
                continue
            # Skip lines ending with colon (like "Problem:", "Requirements:")
            if stripped.endswith(":"):
                continue
            # Found clean lead paragraph
            summary = stripped
            if title:
                break

    # Secondary fallback for summary if still empty and we have lines after H1
    if not summary and after_h1:
        for line in lines:
            stripped = line.strip()
            if (
                stripped
                and not stripped.startswith("#")
                and not stripped.startswith(">")
                and not stripped.startswith("```")
                and not stripped.startswith("~~~")
            ):
                summary = stripped.rstrip(":")
                break

    return title, summary


_ESCAPE_CHARS = str.maketrans({
    "[": "\\[",
    "]": "\\]",
    "*": "\\*",
    "_": "\\_",
    "<": "\\<",
    ">": "\\>",
    "|": "\\|",
    "~": "\\~",
    # ` removed — backticks in link text are valid inline code (BUG-12 fix)
})


def _escape_markdown(text: str) -> str:
    """Escape markdown special chars in titles and summaries for safe rendering."""
    return text.translate(_ESCAPE_CHARS)


def _render_quick_navigation(registry: dict[str, Any]) -> str:
    """Render Quick navigation section from an in-memory registry snapshot."""
    by_section: dict[str, list[dict[str, Any]]] = {}
    for article in registry.get("articles", []):
        path_str = article.get("path", "")
        sec = str(article.get("section", "root") or "root").strip().lower() or "root"
        if path_str.startswith("handoffs/") or sec == "handoffs":
            continue
        by_section.setdefault(sec, []).append(article)

    lines = ["## Quick navigation", ""]
    if not by_section:
        lines.append("*No registered articles.*")
        return "\n".join(lines)

    for section_name in sorted(by_section.keys()):
        articles = sorted(by_section[section_name], key=lambda a: str(a.get("title", "")))
        header_name = "General" if section_name == "root" else section_name.capitalize()
        lines.append(f"### {header_name}")
        for article in articles:
            title_safe = _escape_markdown(article["title"])
            sum_raw = article.get("summary")
            summary = f" — {_escape_markdown(sum_raw)}" if sum_raw else ""
            lines.append(f"- [{title_safe}]({article['path']}){summary}")
        lines.append("")
    return "\n".join(lines).rstrip()


def generate_quick_navigation(wiki_root: Path) -> str:
    """Generate Quick navigation section, grouped by section, sorted by title."""
    registry = load_registry(wiki_root)
    return _render_quick_navigation(registry)


_LAST_UPDATED_LINE_RE = re.compile(r"^last_updated:.*$", re.MULTILINE)


def _index_content_signature(content: str) -> str:
    """Content comparable ignoring the volatile ``last_updated`` stamp.

    Only the leading frontmatter block is normalized: a body line starting
    with ``last_updated:`` is real content and must never compare equal.
    """
    normalized = content.replace("\r\n", "\n")
    if normalized.startswith("---\n"):
        end = normalized.find("\n---", 4)
        if end != -1:
            head, tail = normalized[:end], normalized[end:]
            return _LAST_UPDATED_LINE_RE.sub("last_updated: <volatile>", head) + tail
    return normalized


def _atomic_write_lf_if_changed(target: Path, content: str) -> bool:
    """Write only when content differs beyond the ``last_updated`` stamp.

    Regenerating navigation on a later day must not dirty the worktree with
    timestamp-only diffs: when the rendered index is otherwise identical to
    the file on disk, keep the existing file (and its stamp) untouched.
    Returns True when a write happened.
    """
    if target.is_file():
        raw = target.read_bytes()
        if b"\r\n" not in raw:
            existing = raw.decode("utf-8")
            if _index_content_signature(existing) == _index_content_signature(content):
                return False
    _atomic_write_lf(target, content)
    return True


def _atomic_write_lf(target: Path, content: str) -> None:
    """Atomically write LF-only UTF-8 text to target via temp+replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = create_temp_path(target)
    try:
        tmp_path.write_text(content, encoding="utf-8", newline="\n")
        atomic_replace_with_retry(tmp_path, target)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _render_hierarchical_indexes(
    wiki_root: Path,
    registry: dict[str, Any],
    *,
    existing_root_content: str,
    backlink_label: str,
    today: str,
) -> dict[str, str]:
    """Build {rel_posix_path: file_content} for hierarchical root, section, and shard indexes."""
    from brain79.core.frontmatter import dump_frontmatter, parse_frontmatter

    by_section: dict[str, list[dict[str, Any]]] = {}
    for article in registry.get("articles", []):
        path_str = str(article.get("path", ""))
        if not path_str or path_str.startswith("handoffs/") or is_index_path(path_str):
            continue
        parts = Path(path_str).parts
        sec = parts[0] if len(parts) > 1 else "root"
        if sec.lower() == "handoffs":
            continue
        by_section.setdefault(sec, []).append(article)

    threshold = get_effective_shard_threshold(wiki_root)
    desired_files: dict[str, str] = {}

    # Extract root preamble & preserve existing root frontmatter keys (e.g., x_*)
    norm_root = existing_root_content.replace("\r\n", "\n")
    root_meta: dict[str, Any] = {}
    root_body = norm_root
    if norm_root.startswith("---\n"):
        try:
            root_meta, root_body = parse_frontmatter(norm_root)
        except Exception:
            root_meta = {}
            root_body = norm_root

    root_meta = dict(root_meta)
    root_meta["type"] = "navigation"
    root_meta["index_kind"] = "root"
    root_meta["last_updated"] = today

    root_preamble = re.sub(
        r"## Quick navigation\n.*?(?=\n## |\Z)",
        "",
        root_body,
        flags=re.DOTALL,
    ).rstrip()
    if not root_preamble:
        root_preamble = "# Project index"

    root_nav_lines = ["## Quick navigation", ""]
    folder_sections = sorted(s for s in by_section if s != "root")
    root_articles = sorted(by_section.get("root", []), key=lambda a: str(a.get("title", "")))

    if not folder_sections and not root_articles:
        root_nav_lines.append("*No registered articles.*")
    else:
        for sec in folder_sections:
            sec_articles = by_section[sec]
            sec_title = sec.capitalize()
            n = len(sec_articles)
            unit = "article" if n == 1 else "articles"
            desc = _SECTION_DESCRIPTIONS.get(sec.lower(), f"custom section ({sec})")
            root_nav_lines.append(f"- [{sec_title}]({sec}/INDEX.md) ({n} {unit}) — {desc}")

            if n <= threshold:
                sec_lines = [
                    f"# {sec_title} index",
                    "",
                    "## Quick navigation",
                    "",
                ]
                for art in sorted(sec_articles, key=lambda a: (str(a.get("title", "")), str(a.get("path", "")))):
                    rel_to_sec = Path(art["path"]).relative_to(sec).as_posix()
                    title_safe = _escape_markdown(str(art.get("title") or rel_to_sec))
                    sum_raw = art.get("summary")
                    summary = f" — {_escape_markdown(str(sum_raw))}" if sum_raw else ""
                    sec_lines.append(f"- [{title_safe}]({rel_to_sec}){summary}")
                sec_lines.extend(["", f"[{backlink_label}](../INDEX.md)", ""])
                sec_meta = {
                    "type": "navigation",
                    "index_kind": "section",
                    "section": sec,
                    "last_updated": today,
                }
                desired_files[f"{sec}/INDEX.md"] = dump_frontmatter(sec_meta, "\n".join(sec_lines))
            else:
                shards: dict[str, list[dict[str, Any]]] = {}
                for art in sec_articles:
                    rel_posix = str(art["path"])
                    hex_digit = hashlib.sha256(rel_posix.encode("utf-8")).hexdigest()[:1]
                    shards.setdefault(hex_digit, []).append(art)

                hub_lines = [
                    f"# {sec_title} index",
                    "",
                    "## Quick navigation",
                    "",
                ]
                for hex_digit in sorted(shards.keys()):
                    shard_arts = shards[hex_digit]
                    sn = len(shard_arts)
                    s_unit = "article" if sn == 1 else "articles"
                    hub_lines.append(f"- [Shard {hex_digit}](INDEX-{hex_digit}.md) ({sn} {s_unit})")

                    shard_lines = [
                        f"# {sec_title} index (shard {hex_digit})",
                        "",
                        "## Quick navigation",
                        "",
                    ]
                    for art in sorted(shard_arts, key=lambda a: (str(a.get("title", "")), str(a.get("path", "")))):
                        rel_to_sec = Path(art["path"]).relative_to(sec).as_posix()
                        title_safe = _escape_markdown(str(art.get("title") or rel_to_sec))
                        sum_raw = art.get("summary")
                        summary = f" — {_escape_markdown(str(sum_raw))}" if sum_raw else ""
                        shard_lines.append(f"- [{title_safe}]({rel_to_sec}){summary}")
                    shard_lines.extend(["", f"[{backlink_label}](../INDEX.md)", ""])
                    shard_meta = {
                        "type": "navigation",
                        "index_kind": "shard",
                        "section": sec,
                        "shard": hex_digit,
                        "last_updated": today,
                    }
                    desired_files[f"{sec}/INDEX-{hex_digit}.md"] = dump_frontmatter(
                        shard_meta, "\n".join(shard_lines)
                    )

                hub_lines.extend(["", f"[{backlink_label}](../INDEX.md)", ""])
                hub_meta = {
                    "type": "navigation",
                    "index_kind": "section_hub",
                    "section": sec,
                    "last_updated": today,
                }
                desired_files[f"{sec}/INDEX.md"] = dump_frontmatter(hub_meta, "\n".join(hub_lines))

        if root_articles:
            if folder_sections:
                root_nav_lines.append("")
            root_nav_lines.append("### General")
            for art in root_articles:
                title_safe = _escape_markdown(str(art.get("title") or art["path"]))
                sum_raw = art.get("summary")
                summary = f" — {_escape_markdown(str(sum_raw))}" if sum_raw else ""
                root_nav_lines.append(f"- [{title_safe}]({art['path']}){summary}")

    root_body_out = root_preamble + "\n\n" + "\n".join(root_nav_lines).rstrip() + "\n"
    desired_files["INDEX.md"] = dump_frontmatter(root_meta, root_body_out)
    return desired_files


def _list_existing_index_files(wiki_root: Path) -> list[str]:
    """Return sorted relative POSIX paths of all existing canonical index files under wiki_root."""
    found: list[str] = []
    if not wiki_root.is_dir():
        return found
    for p in wiki_root.iterdir():
        if p.name == "INDEX.md" and p.is_file() and not p.is_symlink():
            found.append("INDEX.md")
        elif p.is_dir() and not p.is_symlink() and p.name not in _EXCLUDED_SCAN_DIRS and not p.name.startswith("."):
            for child in p.iterdir():
                if child.is_file() and not child.is_symlink() and child.name.endswith(".md"):
                    rel = f"{p.name}/{child.name}"
                    if is_index_path(rel):
                        found.append(rel)
    return sorted(found)


def _rollback_index_files(wiki_root: Path, orig_index_files: dict[str, bytes]) -> None:
    """Restore modified snapshotted index files and unlink newly created index files.

    Skips unmodified snapshots and isolates per-file OSError so a read-only section
    directory cannot prevent cleanup of newly created sibling indexes or restoration
    of other modified snapshots.
    """
    for idx_rel, orig_idx_bytes in orig_index_files.items():
        idx_target = wiki_root / idx_rel
        try:
            if idx_target.is_file() and idx_target.read_bytes() == orig_idx_bytes:
                continue
        except OSError:
            pass
        rb_idx_tmp: Path | None = None
        try:
            idx_target.parent.mkdir(parents=True, exist_ok=True)
            rb_idx_tmp = create_temp_path(idx_target, suffix=".idx.rollback")
            rb_idx_tmp.write_bytes(orig_idx_bytes)
            atomic_replace_with_retry(rb_idx_tmp, idx_target)
        except OSError:
            pass
        finally:
            if rb_idx_tmp is not None:
                try:
                    rb_idx_tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    for curr_idx_rel in _list_existing_index_files(wiki_root):
        if curr_idx_rel not in orig_index_files:
            try:
                (wiki_root / curr_idx_rel).unlink(missing_ok=True)
            except OSError:
                pass


def regenerate_index_navigation(wiki_root: Path, *, rebuild: bool = False) -> str:
    """Regenerate Quick navigation section in INDEX.md (and section/shard indexes when hierarchical).

    Follows the global lock hierarchy:
        _registry.lock -> _drift_manifest.lock -> INDEX.md.lock
    Computes the rendered Quick navigation section from the registry snapshot captured under
    _registry.lock and writes index files under INDEX.md.lock before releasing _registry.lock,
    eliminating any unlocked read window (TOCTOU).
    """
    from brain79.core.frontmatter import assert_schema_writable, load_active_schema

    assert_schema_writable(wiki_root)
    active_schema = load_active_schema(wiki_root)
    index_path = wiki_root / "INDEX.md"
    if not index_path.exists():
        raise FileNotFoundError("INDEX.md not found.")

    # Self-heal registry & drift manifest under _registry.lock, then write INDEX.md under INDEX.md.lock
    lock_reg = _get_lock(wiki_root)
    with lock_reg:
        if rebuild:
            registry = _build_registry_from_disk(wiki_root)
            try:
                _save_registry_unlocked(wiki_root, registry)
            except (PermissionError, OSError):
                pass
        else:
            registry = load_registry(wiki_root)
        articles = registry.get("articles", [])
        cleaned: list[dict[str, Any]] = []
        registry_mutated = False
        if not rebuild:
            reg_file = wiki_root / REGISTRY_FILENAME
            if not reg_file.is_file():
                registry_mutated = bool(articles)
            else:
                try:
                    disk_raw = json.loads(reg_file.read_text(encoding="utf-8"))
                    disk_arts = disk_raw.get("articles", []) if isinstance(disk_raw, dict) else []
                    disk_paths = {a.get("path") for a in disk_arts if isinstance(a, dict) and a.get("path")}
                    mem_paths = {a.get("path") for a in articles if isinstance(a, dict) and a.get("path")}
                    if len(disk_arts) != len(articles) or disk_paths != mem_paths:
                        registry_mutated = True
                except (OSError, json.JSONDecodeError):
                    registry_mutated = True
        for a in articles:
            path_str = a.get("path", "")
            raw_sec = a.get("section", "root")
            norm_sec = str(raw_sec or "root").strip().lower() or "root"
            if path_str.startswith("handoffs/") or norm_sec == "handoffs":
                registry_mutated = True
                continue
            if not (wiki_root / path_str).is_file():
                registry_mutated = True
                continue
            if raw_sec != norm_sec:
                a = dict(a)
                a["section"] = norm_sec
                registry_mutated = True
            cleaned.append(a)

        if registry_mutated:
            registry["articles"] = cleaned
            _save_registry_unlocked(wiki_root, registry)

        # Prune stale/inactive/unanchored entries from .brain-79/drift.lock under _drift_lock.lock
        # (strictly before _drift_manifest.lock and INDEX.md.lock per LOCK_HIERARCHY; never swallow ValidationError)
        from brain79.core.drift import DRIFT_LOCK_FILENAME, prune_drift_lock
        from brain79.core.frontmatter import (
            INACTIVE_STATUSES,
            PRE_IMPLEMENTATION_STATUSES,
            parse_frontmatter,
        )

        if (wiki_root / DRIFT_LOCK_FILENAME).exists():
            non_active = INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES
            valid_active_articles: set[str] = set()
            for a in cleaned:
                art_rel = a.get("path", "")
                if not art_rel or art_rel in ("INDEX.md", "SCHEMA.md"):
                    continue
                art_file = wiki_root / art_rel
                if not art_file.is_file():
                    continue
                try:
                    meta, _ = parse_frontmatter(art_file.read_text(encoding="utf-8"))
                except Exception:
                    continue
                status = str(meta.get("status", "")).lower()
                stability = str(meta.get("stability", "")).lower()
                if status in non_active or stability in non_active:
                    continue
                applies_val = meta.get("applies_to")
                has_applies = (isinstance(applies_val, str) and bool(applies_val.strip())) or (
                    isinstance(applies_val, list) and any(bool(x) for x in applies_val)
                )
                if has_applies:
                    valid_active_articles.add(art_rel)
            prune_drift_lock(wiki_root, valid_active_articles)

        manifest_file = wiki_root / ".drift_manifest.json"
        if manifest_file.is_file():
            try:
                drift_lock = acquire_wiki_lock(wiki_root, ".drift_manifest.json", timeout=5.0)
                with drift_lock:
                    if manifest_file.is_file():
                        m_data = json.loads(manifest_file.read_text(encoding="utf-8"))
                        m_articles = m_data.get("articles", {})
                        cleaned_m = {
                            p: entry for p, entry in m_articles.items()
                            if (wiki_root / p).is_file()
                        }
                        if len(cleaned_m) != len(m_articles):
                            m_data["articles"] = cleaned_m
                            tmp_m = create_temp_path(manifest_file)
                            try:
                                tmp_m.write_text(
                                    json.dumps(m_data, indent=2, sort_keys=True) + "\n",
                                    encoding="utf-8",
                                    newline="\n",
                                )
                                atomic_replace_with_retry(tmp_m, manifest_file)
                            finally:
                                if tmp_m.exists():
                                    try:
                                        tmp_m.unlink()
                                    except OSError:
                                        pass
            except Exception:
                pass

        # Acquire INDEX.md.lock while still holding _registry.lock (strict lock order: 1 -> 3)
        index_lock = acquire_wiki_lock(wiki_root, "INDEX.md", timeout=5.0)
        with index_lock:
            content = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
            today = datetime.now(UTC).strftime("%Y-%m-%d")

            if active_schema.index_layout == "hierarchical":
                desired_files = _render_hierarchical_indexes(
                    wiki_root,
                    registry,
                    existing_root_content=content,
                    backlink_label=active_schema.backlink_label,
                    today=today,
                )
                for rel_idx, idx_content in desired_files.items():
                    _atomic_write_lf_if_changed(wiki_root / rel_idx, idx_content)
                for existing_idx in _list_existing_index_files(wiki_root):
                    if existing_idx != "INDEX.md" and existing_idx not in desired_files:
                        try:
                            (wiki_root / existing_idx).unlink()
                        except OSError:
                            pass
            else:
                # Render Quick navigation from the locked registry snapshot (zero unlocked read window)
                new_section = _render_quick_navigation(registry)

                # Update last_updated date in frontmatter to today
                if content.startswith("---\n"):
                    content = re.sub(
                        r"^last_updated:\s*.*$",
                        f"last_updated: {today}",
                        content,
                        flags=re.MULTILINE,
                    )

                # Remove ALL existing Quick navigation sections to avoid duplicates
                cleaned_content = re.sub(
                    r"## Quick navigation\n.*?(?=\n## |\Z)",
                    "",
                    content,
                    flags=re.DOTALL,
                ).rstrip()

                # Insert the new Quick navigation section
                updated = cleaned_content + "\n\n" + new_section + "\n"
                _atomic_write_lf_if_changed(index_path, updated)

    cleanup_legacy_inline_locks(wiki_root)
    return "INDEX.md Quick navigation regenerated."


_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NAV_LINK_RE = re.compile(r"^- \[.*?\]\(([^)]+)\)")
_COUNT_BULLET_RE = re.compile(
    r"^(?P<prefix>- \[[^\]]+\]\([^)]+\) \()(?P<n>\d+) articles?(?P<suffix>\).*)$"
)
_FOOTER_BACKLINK_RE = re.compile(r"^\[[^\]]+\]\(\.\./INDEX\.md\)$")


def _detect_index_format(meta: dict[str, Any]) -> str:
    """Detect index format ('flat', 'root', 'section', 'section_hub', 'shard') from frontmatter."""
    kind = str(meta.get("index_kind", "")).strip().lower()
    if kind in ("root", "section", "section_hub", "shard"):
        return kind
    return "flat"


def _parse_index_for_merge(
    text: str,
) -> tuple[dict[str, Any], str, dict[str, tuple[str, str]], str, str]:
    """Parse an index file into (frontmatter, preamble, nav_entries, footer, format)."""
    from brain79.core.frontmatter import parse_frontmatter

    norm = text.replace("\r\n", "\n")
    meta: dict[str, Any] = {}
    body = norm
    if norm.startswith("---\n") or norm == "---":
        try:
            meta, body = parse_frontmatter(norm)
        except Exception:
            meta = {}
            body = norm

    fmt = _detect_index_format(meta)

    # Split body at `## Quick navigation`
    m_nav = re.search(r"(?m)^## Quick navigation\s*$", body)
    if not m_nav:
        return meta, body.strip(), {}, "", fmt

    preamble = body[: m_nav.start()].strip()
    nav_block = body[m_nav.end() :]
    # Stop if another H2 follows Quick navigation
    m_next_h2 = re.search(r"(?m)^## ", nav_block)
    if m_next_h2:
        nav_block = nav_block[: m_next_h2.start()]

    entries: dict[str, tuple[str, str]] = {}
    footer = ""
    current_section = "_sections" if fmt == "root" else (
        str(meta.get("section") or "root").strip().lower() if fmt in ("section", "section_hub", "shard") else "root"
    )
    for raw_line in nav_block.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if _FOOTER_BACKLINK_RE.match(line):
            footer = line
            continue
        if line.startswith("### "):
            header = line[4:].strip().lower()
            current_section = "root" if header == "general" else header
        elif line.startswith("- ["):
            m_link = _NAV_LINK_RE.match(line)
            if m_link:
                rel_p = m_link.group(1).strip()
                entries[rel_p] = (current_section, line)

    return meta, preamble, entries, footer, fmt


def _render_merged_quick_nav(
    entries: dict[str, tuple[str, str]],
    *,
    fmt: str = "flat",
    footer: str = "",
) -> str:
    """Render merged Quick navigation entries canonically for flat or hierarchical formats."""
    if fmt == "flat":
        by_section: dict[str, list[tuple[str, str]]] = {}
        for path_str, (sec, bullet) in entries.items():
            norm_sec = (sec or "root").strip().lower() or "root"
            if path_str.startswith("handoffs/") or norm_sec == "handoffs":
                continue
            m_title = re.match(r"^- \[([^\]]*)\]", bullet)
            sort_key = m_title.group(1) if m_title else path_str
            by_section.setdefault(norm_sec, []).append((sort_key, bullet))

        lines = ["## Quick navigation", ""]
        if not by_section:
            lines.append("*No registered articles.*")
            return "\n".join(lines)

        for section_name in sorted(by_section.keys()):
            header_name = "General" if section_name == "root" else section_name.capitalize()
            lines.append(f"### {header_name}")
            for _, bullet in sorted(by_section[section_name], key=lambda item: (item[0], item[1])):
                lines.append(bullet)
            lines.append("")
        return "\n".join(lines).rstrip()

    if fmt == "root":
        sec_bullets: list[tuple[str, str]] = []
        root_bullets: list[tuple[str, str]] = []
        for path_str, (sec, bullet) in entries.items():
            if path_str.startswith("handoffs/"):
                continue
            m_title = re.match(r"^- \[([^\]]*)\]", bullet)
            sort_key = m_title.group(1) if m_title else path_str
            if sec == "_sections" or path_str.endswith("/INDEX.md"):
                sec_bullets.append((path_str, bullet))
            else:
                root_bullets.append((sort_key, bullet))

        lines = ["## Quick navigation", ""]
        if not sec_bullets and not root_bullets:
            lines.append("*No registered articles.*")
            return "\n".join(lines)

        for _, bullet in sorted(sec_bullets, key=lambda item: item[0]):
            lines.append(bullet)
        if root_bullets:
            if sec_bullets:
                lines.append("")
            lines.append("### General")
            for _, bullet in sorted(root_bullets, key=lambda item: (item[0], item[1])):
                lines.append(bullet)
        return "\n".join(lines).rstrip()

    # section, section_hub, shard
    items: list[tuple[str, str]] = []
    for path_str, (_, bullet) in entries.items():
        if path_str.startswith("handoffs/"):
            continue
        m_title = re.match(r"^- \[([^\]]*)\]", bullet)
        sort_key = path_str if fmt == "section_hub" else (m_title.group(1) if m_title else path_str)
        items.append((sort_key, bullet))

    lines = ["## Quick navigation", ""]
    if not items:
        lines.append("*No registered articles.*")
    else:
        for _, bullet in sorted(items, key=lambda item: (item[0], item[1])):
            lines.append(bullet)
    if footer:
        lines.extend(["", footer])
    return "\n".join(lines).rstrip()


def _reextract_entry_from_disk(
    wiki_root: Path, rel_path: str, *, section: str | None = None
) -> tuple[str, str] | None:
    """Re-extract (section_lower, bullet_line) from wiki_root / section / rel_path or wiki_root / rel_path."""
    target = wiki_root / rel_path
    resolved_rel = rel_path
    if section and not rel_path.startswith(f"{section}/"):
        candidate = wiki_root / section / rel_path
        if candidate.is_file():
            target = candidate
            resolved_rel = f"{section}/{rel_path}"
    if not target.is_file():
        return None
    try:
        content = target.read_text(encoding="utf-8")
    except OSError:
        return None
    title, summary = extract_title_and_summary(content)
    parts = Path(resolved_rel).parts
    sec = section or (parts[0].strip().lower() if len(parts) > 1 else "root")
    title_safe = _escape_markdown(title or rel_path)
    summary_part = f" — {_escape_markdown(summary)}" if summary else ""
    bullet = f"- [{title_safe}]({rel_path}){summary_part}"
    return (sec or "root", bullet)


def _merge_count_bullet(
    b_bullet: str | None,
    o_bullet: str | None,
    t_bullet: str | None,
) -> str | None:
    """Apply additive 3-way count delta max(0, base + (ours-base) + (theirs-base)) on count bullets."""
    template = o_bullet or t_bullet or b_bullet
    if template is None:
        return None
    m_tmpl = _COUNT_BULLET_RE.match(template)
    if not m_tmpl:
        return None

    def _extract_n(b: str | None, default: int) -> int:
        if b is None:
            return default
        m = _COUNT_BULLET_RE.match(b)
        return int(m.group("n")) if m else default

    base_n = _extract_n(b_bullet, 0)
    ours_n = _extract_n(o_bullet, base_n)
    theirs_n = _extract_n(t_bullet, base_n)
    merged_n = max(0, base_n + (ours_n - base_n) + (theirs_n - base_n))
    unit = "article" if merged_n == 1 else "articles"
    return f"{m_tmpl.group('prefix')}{merged_n} {unit}{m_tmpl.group('suffix')}"


def merge_index_files(
    base_path: Path,
    ours_path: Path,
    theirs_path: Path,
    *,
    wiki_root: Path | None = None,
) -> int:
    """Deterministic 3-way Git merge driver for INDEX.md and hierarchical section/shard indexes (%O, %A, %B).

    Writes the merged result atomically to `ours_path` with LF line endings.
    Returns 0 on clean merge, 1 on format mismatch or preamble conflict (with standard Git conflict markers).
    Operates purely on the three input files without requiring .navigation_registry.json or .locks/.
    """
    from brain79.core.frontmatter import dump_frontmatter

    base_text = base_path.read_text(encoding="utf-8")
    ours_text = ours_path.read_text(encoding="utf-8")
    theirs_text = theirs_path.read_text(encoding="utf-8")

    base_is_empty = not base_text.strip()
    base_meta, base_pre, base_nav, _, _ = _parse_index_for_merge(base_text)
    ours_meta, ours_pre, ours_nav, ours_footer, ours_fmt = _parse_index_for_merge(ours_text)
    theirs_meta, theirs_pre, theirs_nav, theirs_footer, theirs_fmt = _parse_index_for_merge(theirs_text)

    # Incompatible format transition (e.g., section vs section_hub) fails closed with conflict markers
    if ours_fmt != theirs_fmt:
        conflict_content = (
            f"<<<<<<< ours\n{ours_text.rstrip()}\n=======\n{theirs_text.rstrip()}\n>>>>>>> theirs\n"
        )
        _atomic_write_lf(ours_path, conflict_content)
        return 1

    fmt = ours_fmt

    # 1. Merge frontmatter
    merged_meta: dict[str, Any] = {}
    all_keys = set(base_meta.keys()) | set(ours_meta.keys()) | set(theirs_meta.keys())
    for k in sorted(all_keys):
        if k in ("type", "last_updated"):
            continue
        b_v = base_meta.get(k)
        o_v = ours_meta.get(k)
        t_v = theirs_meta.get(k)
        if o_v == t_v:
            if o_v is not None:
                merged_meta[k] = o_v
        elif o_v == b_v or (base_is_empty and o_v is None):
            if t_v is not None:
                merged_meta[k] = t_v
        else:
            if o_v is not None:
                merged_meta[k] = o_v

    merged_meta["type"] = "navigation"
    o_date = str(ours_meta.get("last_updated", "")).strip()
    t_date = str(theirs_meta.get("last_updated", "")).strip()
    valid_dates = [d for d in (o_date, t_date) if _ISO_DATE_RE.match(d)]
    if valid_dates:
        merged_meta["last_updated"] = max(valid_dates)
    elif o_date:
        merged_meta["last_updated"] = o_date
    elif t_date:
        merged_meta["last_updated"] = t_date

    # 2. Merge preamble (3-way)
    preamble_conflict = False
    if ours_pre == theirs_pre or (not base_is_empty and theirs_pre == base_pre):
        merged_pre = ours_pre
    elif not base_is_empty and ours_pre == base_pre:
        merged_pre = theirs_pre
    else:
        preamble_conflict = True
        merged_pre = f"<<<<<<< ours\n{ours_pre}\n=======\n{theirs_pre}\n>>>>>>> theirs"

    # 3. Merge Quick navigation entries (3-way)
    section_for_disk = (
        str(merged_meta.get("section")).strip()
        if fmt in ("section", "shard") and merged_meta.get("section")
        else None
    )
    merged_nav: dict[str, tuple[str, str]] = {}
    all_paths = set(base_nav.keys()) | set(ours_nav.keys()) | set(theirs_nav.keys())
    for p in sorted(all_paths):
        b_e = base_nav.get(p)
        o_e = ours_nav.get(p)
        t_e = theirs_nav.get(p)

        # Additive 3-way count delta for root/section_hub count bullets
        if fmt in ("root", "section_hub") and o_e is not None and t_e is not None:
            merged_count_bullet = _merge_count_bullet(
                b_e[1] if b_e else None,
                o_e[1],
                t_e[1],
            )
            if merged_count_bullet is not None:
                merged_nav[p] = (o_e[0], merged_count_bullet)
                continue

        if o_e == t_e:
            if o_e is not None:
                merged_nav[p] = o_e
        elif not base_is_empty and o_e == b_e:
            # Ours unchanged -> take theirs (including deletion if t_e is None)
            if t_e is not None:
                merged_nav[p] = t_e
        elif not base_is_empty and t_e == b_e:
            # Theirs unchanged -> take ours (including deletion if o_e is None)
            if o_e is not None:
                merged_nav[p] = o_e
        else:
            # Both sides diverged (or empty %O add/add)
            if o_e is None and t_e is not None:
                merged_nav[p] = t_e
            elif t_e is None and o_e is not None:
                merged_nav[p] = o_e
            else:
                reextracted = (
                    _reextract_entry_from_disk(wiki_root, p, section=section_for_disk)
                    if wiki_root is not None
                    else None
                )
                if reextracted is not None:
                    merged_nav[p] = reextracted
                elif o_e is not None:
                    merged_nav[p] = o_e

    merged_footer = ours_footer or theirs_footer
    rendered_nav = _render_merged_quick_nav(merged_nav, fmt=fmt, footer=merged_footer)
    body_parts = [part for part in (merged_pre, rendered_nav) if part]
    final_body = "\n\n".join(body_parts) + "\n"
    final_content = dump_frontmatter(merged_meta, final_body)

    _atomic_write_lf(ours_path, final_content)
    return 1 if preamble_conflict else 0
