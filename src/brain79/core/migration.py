from datetime import UTC, date, datetime
from pathlib import Path
import re
import shutil
from typing import Any
import uuid

from brain79.config import get_project_root, get_wiki_root
from brain79.core.drift import (
    DRIFT_LOCK_FILENAME,
    DRIFT_LOCK_VERSION,
    _SHA256_DIGEST_RE,
    WorkspaceIndex,
    _validate_lock_rel_path,
    compute_applies_to_manifest,
    get_file_last_modified_date,
    load_drift_lock,
    load_drift_manifest,
    save_drift_lock,
)
from brain79.core.frontmatter import (
    INACTIVE_STATUSES,
    PRE_IMPLEMENTATION_STATUSES,
    ActiveSchema,
    LOCATION_TO_TYPE,
    ValidationError,
    is_strictly_active,
    dump_frontmatter,
    load_active_schema,
    normalize_backlink_footer,
    normalize_bullet_colons,
    parse_frontmatter,
    sanitize_summary,
)
from brain79.core.locks import (
    atomic_replace_with_retry,
    cleanup_legacy_inline_locks,
)
from brain79.core.validation import (
    ARTICLE_SIZE_EXEMPT_DIRS,
    MAX_ARTICLE_BYTES,
    MAX_ARTICLE_LINES,
    check_missing_sections,
    is_intra_wiki_section_wildcard,
    resolve_wiki_rel_posix,
    section_wildcard_dir,
    select_primary_from_metas,
)

_TYPE_DEFAULTS: dict[str, dict[str, str]] = {
    "decision": {
        "status": "legacy",
        "date": "<file mtime or today>",
        "deciders": "[migrated]",
    },
    "feature": {
        "status": "legacy",
        "version": "unknown",
    },
    "architecture": {
        "stability": "legacy",
    },
    "topic": {
        "status": "legacy",
    },
    "context": {},
    "log": {
        "date": "<file mtime or today>",
    },
    "changelog": {
        "version": "unknown",
        "date": "<file mtime>",
    },
    "handoff": {
        "session_type": "feature",
        "previous_ref": "none",
    },
    "raw_session": {
        "session_id": "migrated-session",
        "session_type": "feature",
    },
    "raw_commit": {
        "commit_sha": "unknown",
    },
}


def _infer_type_from_location(rel_path: Path, schema: ActiveSchema | None = None) -> str | None:
    """Infer frontmatter type from relative file location using active schema."""
    loc_map = schema.location_to_type if schema else LOCATION_TO_TYPE
    rel_posix = rel_path.as_posix()
    for location_prefix, expected_type in loc_map.items():
        if rel_posix == location_prefix or rel_posix.startswith(location_prefix + "/"):
            return expected_type
    return None


def suggest_relocations(wiki_root: Path) -> str:
    """Suggest directory relocations for articles based on frontmatter type or content inference."""
    schema = load_active_schema(wiki_root)
    suggestions: list[str] = ["# Suggested Article Relocations", ""]

    from brain79.core.navigation import is_index_path

    for md_file in sorted(wiki_root.rglob("*.md")):
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if is_index_path(rel_str) or rel_str == "SCHEMA.md" or rel.parts[0] in ("_raw", ".locks", ".cache"):
            continue

        try:
            content = md_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        except UnicodeDecodeError:
            continue
        if content.startswith("---\n"):
            try:
                meta, _ = parse_frontmatter(content)
                declared_type = meta.get("type")
                if declared_type:
                    expected_dirs = [d for d, t in schema.location_to_type.items() if t == declared_type]
                    if expected_dirs and not any(
                        rel_str == d or rel_str.startswith(d + "/") for d in expected_dirs
                    ):
                        suggestions.append(
                            f"- Move `{rel_str}` → `{expected_dirs[0]}/{rel.name}` (type='{declared_type}')"
                        )
            except Exception:
                pass
        else:
            inferred = _infer_type_from_location(rel, schema=schema)
            if inferred is None and len(rel.parts) == 1:
                known_dirs = [f"`{d}/`" for d in schema.location_to_type.keys() if d not in ("INDEX.md", "handoffs", "_raw/sessions", "_raw/commits")]
                suggestions.append(
                    f"- Loose file in root `{rel_str}` → consider moving into {', '.join(known_dirs)}"
                )

    if len(suggestions) == 2:
        suggestions.append("No relocations suggested. Article locations match declared types.")

    return "\n".join(suggestions)


def _has_index_layout_mismatch(wiki_root: Path, schema: Any) -> bool:
    """Return True if on-disk index structure does not match schema.index_layout."""
    from brain79.core.navigation import is_index_path

    root_index = wiki_root / "INDEX.md"
    if not root_index.is_file():
        return True

    try:
        root_meta, _ = parse_frontmatter(root_index.read_text(encoding="utf-8"))
    except Exception:
        root_meta = {}

    if schema.index_layout == "hierarchical":
        if str(root_meta.get("index_kind", "")).strip() != "root":
            return True
        for entry in wiki_root.iterdir():
            if not entry.is_dir():
                continue
            if entry.name.startswith(".") or entry.name in ("_raw", "handoffs"):
                continue
            has_leaf = any(
                f.is_file() and not is_index_path(f.relative_to(wiki_root).as_posix())
                for f in entry.rglob("*.md")
            )
            if has_leaf and not (entry / "INDEX.md").is_file():
                return True
        return False

    # Flat layout: mismatch if root has hierarchical index_kind or any section index exists
    if str(root_meta.get("index_kind", "")).strip() == "root":
        return True
    for md in wiki_root.rglob("*.md"):
        rel = md.relative_to(wiki_root).as_posix()
        if rel.startswith(".cache/"):
            continue
        if rel != "INDEX.md" and is_index_path(rel):
            return True
    return False


def _plan_handoff_preservation_copies(wiki_root: Path) -> tuple[bool, list[tuple[Path, str, Path | None]]]:
    """Plan C-6 preservation copies for `handoffs/` (SPEC-202612).

    Returns (triggered_by_files, planned) where each planned entry is
    (source, source_rel_posix, destination_or_None); destination None means
    an identical-bytes copy already exists in `_raw/sessions/`. Files are
    processed in sorted relative-path order; a basename of `.gitkeep` at
    any depth is excluded. Symlinks, FIFOs, and other non-regular entries
    abort with OSError before any copy is made."""
    handoffs_dir = wiki_root / "handoffs"
    dest_dir = wiki_root / "_raw" / "sessions"
    entries = sorted(handoffs_dir.rglob("*"), key=lambda p: p.relative_to(handoffs_dir).as_posix())
    regular_files: list[Path] = []
    for entry in entries:
        if entry.is_symlink():
            raise OSError(f"cannot migrate non-regular entry under handoffs/: {entry.relative_to(wiki_root).as_posix()}")
        if entry.is_dir():
            continue
        if not entry.is_file():
            raise OSError(f"cannot migrate non-regular entry under handoffs/: {entry.relative_to(wiki_root).as_posix()}")
        regular_files.append(entry)
    planned: list[tuple[Path, str, Path | None]] = []
    taken: dict[str, bytes | None] = {}  # candidate name -> bytes, or None = exists-but-different/unreadable
    for src in regular_files:
        if src.name == ".gitkeep":
            continue
        rel_posix = src.relative_to(handoffs_dir).as_posix()
        data = src.read_bytes()
        if src.name.endswith(".md"):
            stem, ext = src.name[: -len(".md")], ".md"
        else:
            stem, ext = src.name, ""
        counter = 1
        while True:
            candidate = src.name if counter == 1 else f"{stem}-{counter}{ext}"
            if candidate in taken:
                existing_bytes = taken[candidate]
            else:
                candidate_path = dest_dir / candidate
                if candidate_path.is_symlink() or candidate_path.is_dir():
                    existing_bytes = None
                    taken[candidate] = None
                elif candidate_path.is_file():
                    existing_bytes = candidate_path.read_bytes()
                    taken[candidate] = existing_bytes
                else:
                    existing_bytes = data
                    taken[candidate] = data
                    planned.append((src, rel_posix, candidate_path))
                    break
            if existing_bytes is not None and existing_bytes == data:
                planned.append((src, rel_posix, None))
                break
            counter += 1
    return bool(regular_files), planned


def _preservation_messages(wiki_root: Path, planned: list[tuple[Path, str, Path | None]]) -> list[str]:
    messages: list[str] = []
    for src, rel_posix, dest in planned:
        if dest is None:
            messages.append(f"handoffs/{rel_posix} -> _raw/sessions/{src.name} (already preserved, identical bytes)")
        else:
            messages.append(f"handoffs/{rel_posix} -> _raw/sessions/{dest.name}")
    return messages


def _execute_handoff_preservation_copies(wiki_root: Path, planned: list[tuple[Path, str, Path | None]]) -> list[str]:
    """Copy planned legacy files verbatim into `_raw/sessions/` (C-6).
    Each copy lands via a temp name + atomic replace (F-11) so a mid-write
    failure never leaves a truncated file at the destination name; the
    temp file is unlinked on failure. Any copy failure propagates as
    OSError with earlier completed copies left in place."""
    dest_dir = wiki_root / "_raw" / "sessions"
    dest_dir.mkdir(parents=True, exist_ok=True)
    for src, _rel_posix, dest in planned:
        if dest is None:
            continue
        tmp_dest = dest_dir / f".{dest.name}.tmp.{uuid.uuid4().hex}"
        try:
            shutil.copyfile(src, tmp_dest)
            tmp_dest.replace(dest)
        except BaseException:
            try:
                tmp_dest.unlink(missing_ok=True)
            except OSError:
                pass
            raise
    return _preservation_messages(wiki_root, planned)


def _frontmatter_key_block_range(content: str, key: str) -> tuple[int, int] | None:
    """Return the (start, end) line range of a top-level frontmatter key block."""
    lines = content.split("\n")
    if not lines or lines[0] != "---":
        return None
    end_idx = next((i for i in range(1, len(lines)) if lines[i] == "---"), None)
    if end_idx is None:
        return None
    prefix = f"{key}:"
    for idx in range(1, end_idx):
        line = lines[idx]
        if line.startswith(prefix) and (len(line) == len(prefix) or line[len(prefix)] in (" ", "\t")):
            block_end = idx + 1
            while block_end < end_idx:
                nxt = lines[block_end]
                stripped = nxt.strip()
                if (
                    stripped == ""
                    or stripped.startswith("#")
                    or nxt.startswith((" ", "\t"))
                    or nxt.startswith("-")
                ):
                    block_end += 1
                    continue
                break
            return idx, block_end
    return None


def _preserve_decision_related_bytes(original_content: str, new_content: str) -> str:
    """Restore the original `related` block bytes into reserialized frontmatter (C-13)."""
    orig_range = _frontmatter_key_block_range(original_content, "related")
    if orig_range is None:
        return new_content
    new_range = _frontmatter_key_block_range(new_content, "related")
    if new_range is None:
        return new_content
    orig_lines = original_content.split("\n")[orig_range[0] : orig_range[1]]
    new_lines = new_content.split("\n")
    new_lines[new_range[0] : new_range[1]] = orig_lines
    return "\n".join(new_lines)


def migrate_wiki(wiki_root: Path, dry_run: bool = False, *, anchor_product: bool = False) -> str:
    """Add frontmatter to legacy articles that lack it and upgrade schema/index layout."""
    from brain79.core.frontmatter import assert_schema_writable, clear_schema_cache
    from brain79.core.init_project import (
        sync_git_merge_driver,
        sync_schema_file,
        sync_wiki_gitignore,
    )
    from brain79.core.navigation import is_index_path, register_article

    if not dry_run:
        assert_schema_writable(wiki_root)

    p_root = (wiki_root.parent or get_project_root()).resolve()
    changes: list[str] = []
    skipped: list[str] = []

    # C-6 preservation (SPEC-202612 S3): copies run BEFORE any SCHEMA write
    # so a copy failure leaves SCHEMA at v3 and `handoffs/` untouched
    # (copies already made remain; a rerun completes the rest).
    handoffs_dir = wiki_root / "handoffs"
    preservation_messages: list[str] = []
    remove_handoffs_tree = False
    if handoffs_dir.is_symlink():
        raise OSError("cannot migrate handoffs/: entry is a symlink")
    if handoffs_dir.is_dir():
        schema_version_now: int | None = None
        schema_path_now = wiki_root / "SCHEMA.md"
        if schema_path_now.is_file():
            try:
                meta_now, _ = parse_frontmatter(schema_path_now.read_text(encoding="utf-8"))
                raw_now = meta_now.get("schema_version")
                if isinstance(raw_now, int) and not isinstance(raw_now, bool):
                    schema_version_now = raw_now
            except Exception:
                schema_version_now = None
        # Future (>current) schemas are read-only: never plan a downgrade
        # preservation/removal for them (forward-compat contract).
        triggered_by_files: bool
        planned_copies: list[tuple[Path, str, Path | None]]
        if schema_version_now is not None and schema_version_now > 4:
            triggered_by_files, planned_copies = False, []
        else:
            triggered_by_files, planned_copies = _plan_handoff_preservation_copies(wiki_root)
        if schema_version_now == 3 or triggered_by_files:
            if dry_run:
                preservation_messages = _preservation_messages(wiki_root, planned_copies)
                preservation_messages.append("handoffs/: would remove after preservation copies")
            else:
                preservation_messages = _execute_handoff_preservation_copies(wiki_root, planned_copies)
                remove_handoffs_tree = True

    schema_updated, schema_msg = sync_schema_file(wiki_root, dry_run=dry_run)
    if schema_updated:
        changes.append(f"SCHEMA.md: {schema_msg}")
        if not dry_run:
            clear_schema_cache()

    if remove_handoffs_tree and handoffs_dir.is_dir():
        shutil.rmtree(handoffs_dir)
        preservation_messages.append("handoffs/: removed after preservation copies")
    changes.extend(preservation_messages)

    gi_updated, gi_msg = sync_wiki_gitignore(wiki_root, dry_run=dry_run)
    if gi_updated:
        changes.append(f".gitignore: {gi_msg}")

    ga_updated, ga_msg = sync_git_merge_driver(p_root, install=True, dry_run=dry_run)
    if ga_updated:
        changes.append(f".gitattributes: {ga_msg}")

    schema = load_active_schema(wiki_root)

    ws_index = WorkspaceIndex.build(p_root, wiki_root)
    # Load drift.lock fail-closed (R-1.4, R-5.1)
    existing_lock = load_drift_lock(wiki_root)
    lock_articles: dict[str, Any] = dict(existing_lock["articles"]) if existing_lock is not None else {}
    lock_changed = False

    # Read-only legacy manifest for hydrating leaf targets on drifted hashed articles
    manifest_data = load_drift_manifest(wiki_root, auto_rebuild=False, persist=False)
    manifest_articles: dict[str, Any] = manifest_data.get("articles", {})

    # Prune deleted articles from drift.lock
    for p_art in list(lock_articles.keys()):
        if not (wiki_root / p_art).is_file():
            del lock_articles[p_art]
            lock_changed = True

    # Phase 1 (A10 two-phase): compute post-Paso-B (rel_str, meta, body) for
    # every article in memory before any Paso D lock staging or writes.
    pending: list[dict[str, Any]] = []
    skipped_indexed: list[tuple[int, str]] = []
    seq = 0
    for md_file in sorted(wiki_root.rglob("*.md")):
        cur_seq = seq
        seq += 1
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()

        if is_index_path(rel_str) or rel_str == "SCHEMA.md":
            skipped_indexed.append((cur_seq, f"{rel_str}: protected"))
            continue
        if rel.parts and rel.parts[0] in ("_raw", ".locks", ".cache", "handoffs"):
            skipped_indexed.append((cur_seq, f"{rel_str}: in _raw/ or .locks/"))
            continue

        try:
            content = md_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        except UnicodeDecodeError:
            skipped_indexed.append((cur_seq, f"{rel_str}: invalid UTF-8 encoding"))
            continue
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        file_mtime = datetime.fromtimestamp(md_file.stat().st_mtime, UTC).strftime("%Y-%m-%d")
        inferred_type = _infer_type_from_location(rel, schema=schema)

        if content.startswith("---\n"):
            try:
                meta, body = parse_frontmatter(content)
            except Exception:
                skipped_indexed.append((cur_seq, f"{rel_str}: malformed frontmatter"))
                continue
        else:
            meta = {}
            body = content

        target_type = (meta.get("type") if meta else None) or inferred_type
        if target_type is None:
            skipped_indexed.append((cur_seq, f"{rel_str}: cannot infer type from location"))
            continue

        meta = meta or {}

        # Decisions must not declare applies_to: strip before any Paso D staging.
        if target_type == "decision":
            meta.pop("applies_to", None)

        # Paso A: Campos requeridos por tipo
        meta["type"] = target_type
        if "last_updated" not in meta:
            meta["last_updated"] = today

        defaults = _TYPE_DEFAULTS.get(target_type, {})
        for key, default_template in defaults.items():
            if key not in meta:
                if default_template == "<file mtime>":
                    val = file_mtime
                elif default_template == "<today>":
                    val = today
                elif default_template == "<file mtime or today>":
                    val = file_mtime or today
                else:
                    val = default_template
                meta[key] = val

        if target_type not in ("navigation", "handoff", "raw_session", "raw_commit"):
            if "summary" not in meta or not meta["summary"]:
                from brain79.core.navigation import extract_title_and_summary

                _, extracted_s = extract_title_and_summary(body)
                meta["summary"] = sanitize_summary(extracted_s or f"Legacy migrated {target_type}")
            else:
                meta["summary"] = sanitize_summary(str(meta["summary"]))

        # Paso B: Exención semántica de secciones y tamaño (Tier 2)
        status = str(meta.get("status", "")).lower()
        stability = str(meta.get("stability", "")).lower()
        is_active = status not in INACTIVE_STATUSES and stability not in INACTIVE_STATUSES
        if is_active:
            missing_h2 = check_missing_sections(body, target_type, schema=schema)
            top_dir = rel.parts[0] if len(rel.parts) > 1 else ""
            is_oversized = False
            if top_dir not in ARTICLE_SIZE_EXEMPT_DIRS:
                cand_content = dump_frontmatter(meta, body)
                if (
                    len(cand_content.splitlines()) > MAX_ARTICLE_LINES
                    or len(cand_content.encode("utf-8")) > MAX_ARTICLE_BYTES
                ):
                    is_oversized = True
            if missing_h2 or is_oversized:
                if target_type == "architecture" or "stability" in meta:
                    meta["stability"] = "legacy"
                else:
                    meta["status"] = "legacy"

        # Paso C: Normalización mecánica del cuerpo (Tier 1)
        body = normalize_backlink_footer(
            body,
            rel_str,
            backlink_label=schema.backlink_label,
            canonicalize_legacy=True,
        )
        body = normalize_bullet_colons(body)

        pending.append(
            {
                "seq": cur_seq,
                "md_file": md_file,
                "rel": rel,
                "rel_str": rel_str,
                "content": content,
                "meta": meta,
                "body": body,
            }
        )

    # R-4.2 primary umbrella evaluation over post-Paso-B in-memory metas.
    anchor_decisions: dict[str, dict[str, Any]] = {}
    wiki_rel_mig = resolve_wiki_rel_posix(wiki_root, p_root)
    umbrella_pat = f"{wiki_rel_mig}/features/*.md"

    def _mig_patterns(meta_m: dict[str, Any]) -> list[str]:
        applies_m = meta_m.get("applies_to")
        if isinstance(applies_m, list):
            return [str(x) for x in applies_m if isinstance(x, str) and x.strip()]
        if isinstance(applies_m, str) and applies_m.strip():
            return [applies_m]
        return []

    if schema.profile == "software":
        product_entries: list[tuple[str, dict[str, Any]]] = []
        for _pend in pending:
            _meta_p = _pend["meta"]
            _rel_p = str(_pend["rel_str"])
            _dt_p = str(_meta_p.get("type") or "").strip().lower()
            if _dt_p == "product" and is_strictly_active(_meta_p):
                product_entries.append((_rel_p, _meta_p))
        already_anchored = any(
            section_wildcard_dir(pat_m, schema, wiki_rel=wiki_rel_mig) == "features"
            for _r_m, _meta_m in product_entries
            for pat_m in _mig_patterns(_meta_m)
        )
        primary_rel_mig = None if already_anchored else select_primary_from_metas(product_entries, schema)
        if primary_rel_mig is not None:
            primary_meta_mig = dict(product_entries)[primary_rel_mig]
            if not _mig_patterns(primary_meta_mig):
                curr_dig_m, curr_cnt_m, curr_tgts_m = compute_applies_to_manifest(
                    [umbrella_pat], p_root, wiki_root, exclude_self_path=primary_rel_mig, workspace_index=ws_index
                )
                last_raw_m = primary_meta_mig.get("last_updated")
                if isinstance(last_raw_m, (date, datetime)):
                    last_str_m = last_raw_m.strftime("%Y-%m-%d")
                elif last_raw_m is not None:
                    last_str_m = str(last_raw_m).strip()[:10]
                else:
                    last_str_m = ""
                has_ts_drift_m = bool(re.match(r"^\d{4}-\d{2}-\d{2}$", last_str_m)) and any(
                    (f_date_m := get_file_last_modified_date(p_root / ws_rel_m, p_root)) is not None and f_date_m > last_str_m
                    for ws_rel_m in curr_tgts_m
                )
                if not has_ts_drift_m:
                    kind_m = "safe"
                elif anchor_product:
                    kind_m = "force"
                else:
                    kind_m = "skip"
                anchor_decisions[primary_rel_mig] = {
                    "kind": kind_m,
                    "digest": curr_dig_m,
                    "count": curr_cnt_m,
                    "targets": curr_tgts_m,
                    "last_updated": last_str_m,
                }

    # Phase 2 (A10 two-phase): Paso D lock staging + writes per article.
    for _entry in pending:
        cur_seq = int(_entry["seq"])
        md_file = _entry["md_file"]
        rel = _entry["rel"]
        rel_str = str(_entry["rel_str"])
        content = str(_entry["content"])
        meta = _entry["meta"]
        body = str(_entry["body"])

        # Paso D: Migrate drift state into .brain-79/drift.lock (strictly after Paso B)
        final_status = str(meta.get("status", "")).lower()
        final_stability = str(meta.get("stability", "")).lower()
        is_inactive_or_pre = (
            final_status in INACTIVE_STATUSES
            or final_stability in INACTIVE_STATUSES
            or final_status in PRE_IMPLEMENTATION_STATUSES
            or final_stability in PRE_IMPLEMENTATION_STATUSES
        )

        stored_digest_raw = meta.pop("applies_to_digest", None)
        stored_count_raw = meta.pop("applies_to_count", None)

        anchor_decision = anchor_decisions.get(rel_str)
        if anchor_decision is not None and anchor_decision["kind"] in ("safe", "force"):
            meta["applies_to"] = [umbrella_pat]

        applies = meta.get("applies_to")
        patterns = (
            [str(x) for x in applies]
            if isinstance(applies, list)
            else ([str(applies)] if applies else [])
        )

        if anchor_decision is not None and anchor_decision["kind"] == "skip":
            pass
        elif anchor_decision is not None and anchor_decision["kind"] == "safe":
            if int(anchor_decision["count"]) == 0:
                from brain79.core.drift import EMPTY_SECTION_WILDCARD_DIGEST

                safe_entry: dict[str, Any] = {
                    "digest": EMPTY_SECTION_WILDCARD_DIGEST,
                    "count": 0,
                    "targets": {},
                }
            else:
                safe_entry = {
                    "digest": anchor_decision["digest"],
                    "count": anchor_decision["count"],
                    "targets": anchor_decision["targets"],
                }
            if lock_articles.get(rel_str) != safe_entry:
                lock_articles[rel_str] = safe_entry
                lock_changed = True
        elif anchor_decision is not None and anchor_decision["kind"] == "force":
            if rel_str in lock_articles:
                del lock_articles[rel_str]
                lock_changed = True
        elif is_inactive_or_pre or not patterns:
            if rel_str in lock_articles:
                del lock_articles[rel_str]
                lock_changed = True
        elif rel_str not in lock_articles:
            stored_digest = (
                stored_digest_raw
                if isinstance(stored_digest_raw, str) and _SHA256_DIGEST_RE.match(stored_digest_raw)
                else None
            )
            if stored_digest is not None:
                curr_dig, curr_cnt, curr_tgts = compute_applies_to_manifest(
                    patterns, p_root, wiki_root, exclude_self_path=rel_str, workspace_index=ws_index
                )
                if curr_dig == stored_digest:
                    lock_articles[rel_str] = {
                        "digest": curr_dig,
                        "count": curr_cnt,
                        "targets": curr_tgts,
                    }
                    lock_changed = True
                else:
                    stored_count = (
                        stored_count_raw
                        if isinstance(stored_count_raw, int)
                        and not isinstance(stored_count_raw, bool)
                        and stored_count_raw >= 0
                        else 0
                    )
                    hydrated_targets: dict[str, str] = {}
                    man_entry = manifest_articles.get(rel_str)
                    if (
                        isinstance(man_entry, dict)
                        and man_entry.get("digest") == stored_digest
                        and isinstance(man_entry.get("targets"), dict)
                    ):
                        try:
                            candidate_targets: dict[str, str] = {}
                            valid_manifest = True
                            for k, v in man_entry["targets"].items():
                                valid_k = _validate_lock_rel_path(k, forbid_wiki_prefix=False)
                                if not isinstance(v, str) or not _SHA256_DIGEST_RE.match(v):
                                    valid_manifest = False
                                    break
                                candidate_targets[valid_k] = v
                            if valid_manifest:
                                hydrated_targets = candidate_targets
                                if hydrated_targets:
                                    stored_count = len(hydrated_targets)
                        except ValidationError:
                            hydrated_targets = {}
                    lock_articles[rel_str] = {
                        "digest": stored_digest,
                        "count": stored_count,
                        "targets": hydrated_targets,
                    }
                    lock_changed = True
            else:
                curr_dig, curr_cnt, curr_tgts = compute_applies_to_manifest(
                    patterns, p_root, wiki_root, exclude_self_path=rel_str, workspace_index=ws_index
                )
                wiki_rel_mig = resolve_wiki_rel_posix(wiki_root, p_root)
                if (
                    curr_dig is None
                    and curr_cnt == 0
                    and patterns
                    and all(is_intra_wiki_section_wildcard(pat, schema, wiki_rel=wiki_rel_mig) for pat in patterns)
                ):
                    from brain79.core.drift import EMPTY_SECTION_WILDCARD_DIGEST

                    lock_articles[rel_str] = {
                        "digest": EMPTY_SECTION_WILDCARD_DIGEST,
                        "count": 0,
                        "targets": {},
                    }
                    lock_changed = True
                elif curr_dig is not None:
                    last_updated_raw = meta.get("last_updated")
                    if isinstance(last_updated_raw, (date, datetime)):
                        last_updated = last_updated_raw.strftime("%Y-%m-%d")
                    elif last_updated_raw is not None:
                        last_updated = str(last_updated_raw).strip()[:10]
                    else:
                        last_updated = ""
                    if re.match(r"^\d{4}-\d{2}-\d{2}$", last_updated):
                        has_ts_drift = any(
                            (f_date := get_file_last_modified_date(p_root / ws_rel, p_root)) is not None
                            and f_date > last_updated
                            for ws_rel in curr_tgts
                        )
                        if not has_ts_drift:
                            lock_articles[rel_str] = {
                                "digest": curr_dig,
                                "count": curr_cnt,
                                "targets": curr_tgts,
                            }
                            lock_changed = True

        new_content = dump_frontmatter(meta, body)
        if str(meta.get("type") or "").strip().lower() == "decision":
            new_content = _preserve_decision_related_bytes(content, new_content)
        content_changed = new_content != content

        if content_changed:
            if not dry_run:
                tmp_path = md_file.with_suffix(f".tmp.{uuid.uuid4().hex}")
                try:
                    tmp_path.write_text(new_content, encoding="utf-8", newline="\n")
                    atomic_replace_with_retry(tmp_path, md_file)
                    try:
                        from brain79.core.navigation import extract_title_and_summary

                        title, summary = extract_title_and_summary(new_content)
                        sec = rel.parts[0] if len(rel.parts) > 1 else "root"
                        register_article(wiki_root, rel_str, title, summary, sec)
                    except Exception:
                        pass
                except Exception:
                    if tmp_path.exists():
                        try:
                            tmp_path.unlink()
                        except OSError:
                            pass
                    raise
            if anchor_decision is not None and anchor_decision["kind"] == "force" and dry_run:
                changes.append(f"{rel_str} (will surface drift against newer features/*.md)")
            else:
                changes.append(rel_str)
        else:
            skipped_indexed.append((cur_seq, f"{rel_str}: up-to-date"))

        if anchor_decision is not None and anchor_decision["kind"] == "skip":
            skipped_indexed.append((
                cur_seq,
                f"{rel_str}: skipped automatic umbrella anchoring (newer features/*.md modified after "
                f"{anchor_decision['last_updated']}; update '{rel_str}' via session_commit or run "
                f"'brain79 migrate --apply --anchor-product' to anchor and surface drift)",
            ))

    if lock_changed and f"{DRIFT_LOCK_FILENAME}: updated drift lockfile" not in changes:
        changes.append(f"{DRIFT_LOCK_FILENAME}: updated drift lockfile")

    article_or_schema_changed = schema_updated or any(
        not c.startswith(f"{DRIFT_LOCK_FILENAME}:")
        and not c.startswith(".gitignore:")
        and not c.startswith(".gitattributes:")
        for c in changes
    )
    needs_index_regen = bool(article_or_schema_changed)
    if not needs_index_regen and _has_index_layout_mismatch(wiki_root, schema):
        needs_index_regen = True
    if not needs_index_regen:
        try:
            from brain79.core.lint_organizational import (
                check_index_desync,
                check_navigation_freshness,
            )

            if check_index_desync(wiki_root) or check_navigation_freshness(wiki_root):
                needs_index_regen = True
        except Exception:
            pass

    if needs_index_regen and dry_run:
        changes.append("INDEX.md: would regenerate navigation index tree")

    if not dry_run:
        if lock_changed:
            save_drift_lock(
                wiki_root,
                {"version": DRIFT_LOCK_VERSION, "articles": lock_articles},
            )
        cleanup_legacy_inline_locks(wiki_root)
        if needs_index_regen:
            try:
                from brain79.core.navigation import regenerate_index_navigation

                regenerate_index_navigation(wiki_root)
            except ValidationError as ve:
                if any(iss.get("rule") == "corrupt_drift_lock" for iss in ve.issues):
                    raise
            except Exception:
                pass

    skipped = [msg for _, msg in sorted(skipped_indexed, key=lambda item: item[0])]

    report_lines = [
        f"# Migration Report ({'DRY RUN' if dry_run else 'APPLIED'})",
        "",
        f"## Changes ({len(changes)})",
    ]
    for change in changes:
        report_lines.append(f"- {change}")
    report_lines.append("")
    report_lines.append(f"## Skipped ({len(skipped)})")
    for skip in skipped:
        report_lines.append(f"- {skip}")
    return "\n".join(report_lines)
