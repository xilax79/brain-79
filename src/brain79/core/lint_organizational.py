from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Literal

from brain79.config import get_wiki_root
from brain79.core.drift import WorkspaceIndex, match_applies_to_pattern
from brain79.core.frontmatter import (
    INACTIVE_STATUSES,
    LEGACY_BACKLINK_MARKERS,
    PRE_IMPLEMENTATION_STATUSES,
    ValidationError,
    infer_type_for_path,
    is_corpus_active,
    is_non_retired,
    is_strictly_active,
    load_active_schema,
    parse_frontmatter,
    validate_frontmatter,
    validate_location_consistency,
)
from brain79.core.locks import normalize_posix_input
from brain79.core.navigation import is_index_path, load_registry
from brain79.core.validation import (
    DECISION_BULLET_STRICT,
    DECISION_HEADER_STRICT,
    INDEX_ALLOWED_H2,
    MAX_ARTICLE_BYTES,
    MAX_ARTICLE_LINES,
    NEAR_ARTICLE_BYTES_THRESHOLD,
    _is_article_size_exempt,
    SHIPPED_SPECIFICATION_REGEX,
    TECHNICAL_DEBT_BULLET_STRICT,
    TECHNICAL_DEBT_HEADER_STRICT,
    TEMPORAL_MILESTONE_REGEX,
    _mask_code_fences,
    get_index_max_lines,
    is_intra_wiki_section_wildcard,
    is_root_wide_md_wildcard,
    resolve_wiki_rel_posix,
    section_wildcard_dir,
    select_primary_product_anchor,
)


@dataclass
class OrganizationalIssue:
    rule: str
    path: str
    line: int | None
    severity: Literal["error", "warning", "info"]
    message: str
    actionable: str


def _filter_md_files(wiki_root: Path) -> list[Path]:
    """Return all markdown files excluding _raw/, .locks/, and .cache/ derived state."""
    return [
        f for f in sorted(wiki_root.rglob("*.md"))
        if "_raw" not in f.parts and ".locks" not in f.parts and ".cache" not in f.parts
    ]


@dataclass(frozen=True)
class _LintSnapshotEntry:
    """Single parsed snapshot for one candidate .md file (R-2.2)."""

    content: str
    meta: dict[str, Any]
    body: str
    parse_error: Exception | None
    read_error: Exception | None


def _build_lint_snapshot(md_files: list[Path]) -> dict[Path, _LintSnapshotEntry]:
    """Read and parse each candidate .md exactly once for one lint invocation."""
    snapshot: dict[Path, _LintSnapshotEntry] = {}
    for md_file in md_files:
        try:
            content = md_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        except Exception as exc:
            snapshot[md_file] = _LintSnapshotEntry("", {}, "", None, exc)
            continue
        try:
            meta, body = parse_frontmatter(content)
            snapshot[md_file] = _LintSnapshotEntry(content, meta or {}, body, None, None)
        except Exception as exc:
            snapshot[md_file] = _LintSnapshotEntry(content, {}, content, exc, None)
    return snapshot


def _snapshot_content(
    snapshot: dict[Path, _LintSnapshotEntry] | None, md_file: Path
) -> str:
    """Return snapshot content, raising the stored read error; legacy read when no snapshot."""
    if snapshot is not None:
        entry = snapshot.get(md_file)
        if entry is not None:
            if entry.read_error is not None:
                raise entry.read_error
            return entry.content
    return md_file.read_text(encoding="utf-8").replace("\r\n", "\n")


def _snapshot_parse(
    snapshot: dict[Path, _LintSnapshotEntry] | None, md_file: Path, content: str
) -> tuple[dict[str, Any], str]:
    """Return snapshot meta/body, raising the stored parse error; legacy parse when no snapshot."""
    if snapshot is not None:
        entry = snapshot.get(md_file)
        if entry is not None:
            if entry.parse_error is not None:
                raise entry.parse_error
            return entry.meta, entry.body
    return parse_frontmatter(content)


def check_index_size(wiki_root: Path) -> list[OrganizationalIssue]:
    """Check if INDEX.md (and any section/shard indexes) exceeds max line count limit."""
    from brain79.core.navigation import _list_existing_index_files

    max_lines = get_index_max_lines(wiki_root)
    issues: list[OrganizationalIssue] = []
    for rel_idx in _list_existing_index_files(wiki_root):
        idx_path = wiki_root / rel_idx
        if not idx_path.is_file():
            continue
        content = idx_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        line_count = len(content.splitlines())
        if line_count > max_lines:
            issues.append(
                OrganizationalIssue(
                    rule="index_size_limit",
                    path=rel_idx,
                    line=None,
                    severity="error",
                    message=f"{rel_idx} exceeds {max_lines} lines (current: {line_count}).",
                    actionable="Run `brain79 lint --suggest-extract` to identify blocks to move.",
                )
            )
    return issues


def check_frontmatter_consistency(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Every article (except index files, SCHEMA.md, and _raw/) MUST have valid frontmatter."""
    from brain79.core.navigation import is_index_path

    issues = []
    schema = load_active_schema(wiki_root)
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if is_index_path(rel_str) or rel_str == "SCHEMA.md" or rel.parts[0] in ("_raw", ".locks"):
            continue

        if md_file.stat().st_size == 0:
            continue

        try:
            content = _snapshot_content(snapshot, md_file)
            if not content.startswith("---\n"):
                issues.append(
                    OrganizationalIssue(
                        rule="frontmatter_missing",
                        path=rel_str,
                        line=1,
                        severity="error",
                        message="Article lacks frontmatter.",
                        actionable="Add frontmatter with `type`, `summary`, and `last_updated` fields.",
                    )
                )
                continue

            meta, _ = _snapshot_parse(snapshot, md_file, content)
            advisories: list[dict[str, str]] = []
            try:
                validate_frontmatter(meta, rel_str, schema=schema, advisories=advisories)
            except ValidationError as ve:
                for vi in ve.issues:
                    issues.append(
                        OrganizationalIssue(
                            rule=vi.get("rule", "frontmatter_invalid"),
                            path=rel_str,
                            line=1,
                            severity="error",
                            message=vi.get("message", str(ve)),
                            actionable=vi.get("actionable", "Review schema requirements."),
                        )
                    )
            for adv in advisories:
                issues.append(
                    OrganizationalIssue(
                        rule=adv.get("rule", "frontmatter_unknown_key"),
                        path=rel_str,
                        line=1,
                        severity="info",
                        message=adv.get("message", ""),
                        actionable=adv.get("actionable", "Remove unknown key or prefix with x_."),
                    )
                )
        except Exception as exc:
            issues.append(
                OrganizationalIssue(
                    rule="frontmatter_invalid",
                    path=rel_str,
                    line=1,
                    severity="error",
                    message=f"Invalid frontmatter: {exc}",
                    actionable="Fix frontmatter YAML syntax.",
                )
            )
    return issues


def check_type_location_mismatch(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Validate that article frontmatter type matches file location."""
    issues = []
    schema = load_active_schema(wiki_root)
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        # C-5 dual-read: legacy files under handoffs/ (schema v3 wikis, until
        # migration) never emit type-location errors.
        if rel_str in ("SCHEMA.md",) or rel.parts[0] in ("_raw", ".locks", "handoffs"):
            continue

        try:
            content = _snapshot_content(snapshot, md_file)
            meta, _ = _snapshot_parse(snapshot, md_file, content)
            if not meta or "type" not in meta:
                continue

            declared_type = meta["type"]
            if declared_type not in schema.types:
                issues.append(
                    OrganizationalIssue(
                        rule="type_invalid",
                        path=rel_str,
                        line=None,
                        severity="error",
                        message=f"Unknown frontmatter type '{declared_type}'.",
                        actionable=f"Use one of: {sorted(schema.types.keys())}",
                    )
                )
                continue

            try:
                validate_location_consistency(meta, rel_str, schema=schema)
            except Exception as exc:
                expected_dirs = [d for d, t in schema.location_to_type.items() if t == declared_type]
                exp_msg = f"'{expected_dirs[0]}/'" if expected_dirs else "matching directory"
                issues.append(
                    OrganizationalIssue(
                        rule="type_location_mismatch",
                        path=rel_str,
                        line=None,
                        severity="error",
                        message=str(exc),
                        actionable=f"Move file to {exp_msg} or change frontmatter type.",
                    )
                )
        except Exception:
            pass
    return issues


def check_decision_leakage(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Detect structural decision declarations in non-decision directories."""
    issues = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if rel.parts[0] in ("decisions", "_raw", ".locks", "handoffs") or (is_index_path(rel_str) or rel_str == "SCHEMA.md"):
            continue

        content = _snapshot_content(snapshot, md_file)
        masked_content = _mask_code_fences(content)

        for line_no, line in enumerate(masked_content.splitlines(), start=1):
            if DECISION_BULLET_STRICT.search(line) or DECISION_HEADER_STRICT.search(line):
                issues.append(
                    OrganizationalIssue(
                        rule="decision_leakage",
                        path=rel_str,
                        line=line_no,
                        severity="warning",
                        message=f"Decision declaration detected: `{line[:80].strip()}`",
                        actionable=f"Move to 'decisions/{rel.stem}.md' if this is a structural decision.",
                    )
                )
    return issues


def check_technical_debt_leakage(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Detect technical debt declarations outside features/ or decisions/ (software profile only)."""
    schema = load_active_schema(wiki_root)
    if not schema.supports_technical_debt_leakage:
        return []

    issues = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if rel.parts[0] in ("features", "decisions", "_raw", ".locks", "handoffs") or (is_index_path(rel_str) or rel_str == "SCHEMA.md"):
            continue

        content = _snapshot_content(snapshot, md_file)
        masked_content = _mask_code_fences(content)

        for line_no, line in enumerate(masked_content.splitlines(), start=1):
            if TECHNICAL_DEBT_BULLET_STRICT.search(line) or TECHNICAL_DEBT_HEADER_STRICT.search(line):
                issues.append(
                    OrganizationalIssue(
                        rule="technical_debt_leakage",
                        path=rel_str,
                        line=line_no,
                        severity="warning",
                        message=f"Technical debt declaration detected: `{line[:80].strip()}`",
                        actionable="Move technical debt items to 'features/' or 'decisions/'.",
                    )
                )
    return issues


def check_article_atomicity(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Detect non-atomic or overly large articles (>400 lines, >20480 bytes, or >7 H2 headings)."""
    issues = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        content = _snapshot_content(snapshot, md_file)
        try:
            meta, _ = _snapshot_parse(snapshot, md_file, content)
        except Exception:
            meta = {}
        if _is_article_size_exempt(rel_str, meta):
            continue

        lines = content.splitlines()
        byte_len = len(content.encode("utf-8"))
        masked_content = _mask_code_fences(content)
        masked_lines = masked_content.splitlines()
        h2_count = sum(1 for line in masked_lines if line.startswith("## "))

        if len(lines) > MAX_ARTICLE_LINES or byte_len > MAX_ARTICLE_BYTES:
            issues.append(
                OrganizationalIssue(
                    rule="article_too_large",
                    path=rel_str,
                    line=None,
                    severity="warning",
                    message=f"Article has {len(lines)} lines and {byte_len} bytes (max recommended: {MAX_ARTICLE_LINES} lines / {MAX_ARTICLE_BYTES} bytes).",
                    actionable="Split into multiple focused articles.",
                )
            )

        if NEAR_ARTICLE_BYTES_THRESHOLD <= byte_len <= MAX_ARTICLE_BYTES:
            issues.append(
                OrganizationalIssue(
                    rule="near_byte_ceiling",
                    path=rel_str,
                    line=None,
                    severity="info",
                    message=f"Article is {byte_len} bytes, approaching the byte ceiling (near threshold {NEAR_ARTICLE_BYTES_THRESHOLD} bytes, ceiling {MAX_ARTICLE_BYTES} bytes).",
                    actionable="Split or distill the article before it exceeds 20480 bytes.",
                )
            )

        # Composite heuristic for maximum allowed H2 sections:
        # 1. Checklists, roadmaps, backlogs, glossaries, or outlines: up to 15 H2s
        # 2. Compact articles (<= 150 lines): up to 12 H2s
        # 3. Standard prose articles (> 150 lines): up to 10 H2s
        lower_name = md_file.name.lower()
        is_structured_list = any(
            term in lower_name for term in ("checklist", "roadmap", "backlog", "glossary", "outline")
        )
        if not is_structured_list:
            task_checkboxes = sum(
                1 for line in masked_lines if line.strip().startswith(("- [ ]", "- [x]", "- [X]"))
            )
            if task_checkboxes >= 5:
                is_structured_list = True
            elif "tags:" in content:
                for line in lines[:30]:
                    if line.strip().startswith("---") and lines[:30].index(line) > 0:
                        break
                    if any(
                        term in line.lower()
                        for term in ("checklist", "roadmap", "backlog", "glossary", "outline")
                    ):
                        is_structured_list = True
                        break

        if is_structured_list:
            max_h2 = 15
        elif len(lines) <= 150:
            max_h2 = 12
        else:
            max_h2 = 10

        if h2_count > max_h2:
            issues.append(
                OrganizationalIssue(
                    rule="article_not_atomic",
                    path=rel_str,
                    line=None,
                    severity="warning",
                    message=f"Article has {h2_count} H2 sections (max recommended: {max_h2}).",
                    actionable="Consider splitting into multiple articles, one topic each.",
                )
            )
    return issues


def check_prohibited_content(wiki_root: Path) -> list[OrganizationalIssue]:
    """Check INDEX.md and section/shard indexes for non-whitelisted H2 headers or decision bullets."""
    from brain79.core.navigation import _list_existing_index_files

    issues: list[OrganizationalIssue] = []
    for rel_idx in _list_existing_index_files(wiki_root):
        idx_path = wiki_root / rel_idx
        if not idx_path.is_file():
            continue

        content = idx_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        masked_content = _mask_code_fences(content)

        for line_no, line in enumerate(masked_content.splitlines(), start=1):
            if line.startswith("## "):
                h2_text = line[3:].strip()
                if h2_text not in INDEX_ALLOWED_H2:
                    issues.append(
                        OrganizationalIssue(
                            rule="index_prohibited_header",
                            path=rel_idx,
                            line=line_no,
                            severity="error",
                            message=f"Prohibited section header '## {h2_text}' in {rel_idx}.",
                            actionable=f"Allowed H2 headers in {rel_idx}: {sorted(INDEX_ALLOWED_H2)}",
                        )
                    )

            if (
                DECISION_BULLET_STRICT.search(line)
                or DECISION_HEADER_STRICT.search(line)
                or TECHNICAL_DEBT_BULLET_STRICT.search(line)
                or TECHNICAL_DEBT_HEADER_STRICT.search(line)
            ):
                issues.append(
                    OrganizationalIssue(
                        rule="index_prohibited_content",
                        path=rel_idx,
                        line=line_no,
                        severity="error",
                        message=f"Prohibited decision or technical debt entry in {rel_idx}: `{line[:80].strip()}`",
                        actionable="Move decisions to 'decisions/' and technical debt to 'features/'.",
                    )
                )

    return issues


def _extract_hierarchical_linked_leaf_paths(wiki_root: Path) -> set[str]:
    """Traverse root -> section -> shard index hierarchy and return all linked leaf article paths."""
    import collections
    import posixpath
    from urllib.parse import unquote
    from brain79.core.lint import _extract_raw_link_targets
    from brain79.core.navigation import is_index_path

    visited_indexes: set[str] = {"INDEX.md"}
    queue: collections.deque[str] = collections.deque(["INDEX.md"])
    leaf_paths: set[str] = set()

    while queue:
        curr_rel = queue.popleft()
        curr_file = wiki_root / curr_rel
        if not curr_file.is_file():
            continue
        content = curr_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        qn_match = re.search(r"## Quick navigation\n(.*?)(?=\n## |\Z)", content, re.DOTALL)
        if not qn_match:
            continue

        parent_dir = posixpath.dirname(curr_rel)
        for raw in _extract_raw_link_targets(qn_match.group(1)):
            if "://" in raw or raw.startswith(("#", "mailto:", "//")):
                continue
            cleaned = unquote(raw.split("#", 1)[0].strip()).replace("\\", "/")
            if not cleaned.endswith(".md"):
                continue
            if cleaned.startswith("/"):
                norm = posixpath.normpath(cleaned.lstrip("/"))
            elif parent_dir:
                norm = posixpath.normpath(f"{parent_dir}/{cleaned}")
            else:
                norm = posixpath.normpath(cleaned)

            if norm.startswith("..") or norm == "SCHEMA.md":
                continue
            if norm.startswith(("_raw/", ".locks/", "handoffs/")):
                continue
            if is_index_path(norm):
                if norm not in visited_indexes and (wiki_root / norm).is_file():
                    visited_indexes.add(norm)
                    queue.append(norm)
            else:
                leaf_paths.add(norm)

    return leaf_paths


def check_navigation_freshness(wiki_root: Path) -> list[OrganizationalIssue]:
    """Detect desync between navigation registry and INDEX.md (or hierarchical index tree)."""
    issues = []
    registry = load_registry(wiki_root)
    index_path = wiki_root / "INDEX.md"
    if not index_path.exists():
        return []

    active_schema = load_active_schema(wiki_root)
    if active_schema.index_layout == "hierarchical":
        linked_leaves = _extract_hierarchical_linked_leaf_paths(wiki_root)
        for article in registry.get("articles", []):
            path_str = article.get("path", "")
            if path_str.startswith("handoffs/") or article.get("section") == "handoffs":
                continue
            if path_str and path_str not in linked_leaves:
                issues.append(
                    OrganizationalIssue(
                        rule="navigation_desync",
                        path="INDEX.md",
                        line=None,
                        severity="warning",
                        message=f"Registered article '{path_str}' is missing from hierarchical Quick navigation.",
                        actionable="Run `brain79 navigate --regenerate` to sync Quick navigation.",
                    )
                )
        return issues

    index_content = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    qn_match = re.search(r"## Quick navigation\n(.*?)(?=\n## |\Z)", index_content, re.DOTALL)
    qn_content = qn_match.group(1) if qn_match else ""

    for article in registry.get("articles", []):
        path_str = article.get("path", "")
        if path_str.startswith("handoffs/") or article.get("section") == "handoffs":
            continue
        if path_str and path_str not in qn_content:
            issues.append(
                OrganizationalIssue(
                    rule="navigation_desync",
                    path="INDEX.md",
                    line=None,
                    severity="warning",
                    message=f"Registered article '{path_str}' is missing from INDEX.md Quick navigation.",
                    actionable="Run `brain79 navigate --regenerate` to sync Quick navigation.",
                )
            )
    return issues


def _extract_quick_nav_paths(index_content: str) -> set[str]:
    """Extract normalized wiki-relative .md article paths linked in INDEX.md ## Quick navigation."""
    import posixpath
    from urllib.parse import unquote
    from brain79.core.lint import _extract_raw_link_targets

    qn_match = re.search(r"## Quick navigation\n(.*?)(?=\n## |\Z)", index_content, re.DOTALL)
    if not qn_match:
        return set()

    paths: set[str] = set()
    for raw in _extract_raw_link_targets(qn_match.group(1)):
        if "://" in raw or raw.startswith(("#", "mailto:", "//")):
            continue
        cleaned = unquote(raw.split("#", 1)[0].strip()).replace("\\", "/")
        if not cleaned.endswith(".md"):
            continue
        norm = posixpath.normpath(cleaned.lstrip("/"))
        if norm.startswith("..") or norm in ("INDEX.md", "SCHEMA.md"):
            continue
        if norm.startswith(("_raw/", ".locks/", "handoffs/")):
            continue
        paths.add(norm)
    return paths


def check_index_desync(wiki_root: Path) -> list[OrganizationalIssue]:
    """Detect missing or stale article links between on-disk indexable .md files and Quick navigation."""
    index_path = wiki_root / "INDEX.md"
    if not index_path.is_file():
        return []

    from brain79.core.navigation import _scan_indexable_md_files

    on_disk = {rel_path for rel_path, _ in _scan_indexable_md_files(wiki_root)}
    active_schema = load_active_schema(wiki_root)
    if active_schema.index_layout == "hierarchical":
        linked = _extract_hierarchical_linked_leaf_paths(wiki_root)
    else:
        index_content = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        linked = _extract_quick_nav_paths(index_content)

    missing = sorted(on_disk - linked)
    stale = sorted(linked - on_disk)
    if not missing and not stale:
        return []

    parts: list[str] = []
    if missing:
        sample = ", ".join(missing[:5])
        suffix = f" (+{len(missing) - 5} more)" if len(missing) > 5 else ""
        parts.append(f"missing {len(missing)} on-disk article(s): {sample}{suffix}")
    if stale:
        sample = ", ".join(stale[:5])
        suffix = f" (+{len(stale) - 5} more)" if len(stale) > 5 else ""
        parts.append(f"contains {len(stale)} stale link(s): {sample}{suffix}")

    return [
        OrganizationalIssue(
            rule="index_desync",
            path="INDEX.md",
            line=None,
            severity="error",
            message=f"INDEX.md Quick navigation is out of sync with disk ({'; '.join(parts)}).",
            actionable="Run 'brain79 navigate --regenerate --rebuild'",
        )
    ]


def check_legacy_articles(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Report articles with status=legacy or stability=legacy."""
    issues = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if (is_index_path(rel_str) or rel_str == "SCHEMA.md") or rel.parts[0] in ("_raw", ".locks", "handoffs"):
            continue

        try:
            content = _snapshot_content(snapshot, md_file)
            meta, _ = _snapshot_parse(snapshot, md_file, content)
            if meta.get("status") == "legacy" or meta.get("stability") == "legacy":
                issues.append(
                    OrganizationalIssue(
                        rule="legacy_needs_review",
                        path=rel_str,
                        line=None,
                        severity="info",
                        message="Article has status/stability=legacy; needs review.",
                        actionable="Review content and update status to shipped/accepted/stable.",
                    )
                )
        except Exception:
            pass
    return issues


def check_force_skipped_articles(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Report articles created with validation=force_skip."""
    issues = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if (is_index_path(rel_str) or rel_str == "SCHEMA.md") or rel.parts[0] in ("_raw", ".locks", "handoffs"):
            continue

        try:
            content = _snapshot_content(snapshot, md_file)
            meta, _ = _snapshot_parse(snapshot, md_file, content)
            if (
                meta.get("validation") == "force_skip"
                or meta.get("force_validation_skipped") is True
                or str(meta.get("force_validation_skipped")).lower() == "true"
            ):
                issues.append(
                    OrganizationalIssue(
                        rule="force_skipped_article",
                        path=rel_str,
                        line=None,
                        severity="warning",
                        message="Article was written with validation=force_skip.",
                        actionable="Review article content and remove validation=force_skip flag when compliant.",
                    )
                )
        except Exception:
            pass
    return issues


UNFILLED_PLACEHOLDER_PATTERNS = re.compile(
    r"<!--\s*((?:project\s+name|one\s+sentence|e\.g\.,?\s+active|e\.g\.?|active\s+development|beta|production|maintenance|fill\s+in).*?)\s*-->",
    re.IGNORECASE,
)


def check_unfilled_placeholders(wiki_root: Path) -> list[OrganizationalIssue]:
    """Detect unfilled HTML comment placeholders in INDEX.md.

    The default brain79 init template leaves several `<!-- placeholder -->` comments
    in INDEX.md for users to fill in. This check ensures those are completed.

    Returns:
        List of OrganizationalIssue with rule='index_unfilled_placeholder'.
    """
    issues: list[OrganizationalIssue] = []
    index_path = wiki_root / "INDEX.md"
    if not index_path.exists():
        return issues

    content = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    masked = _mask_code_fences(content)

    for line_no, line in enumerate(masked.splitlines(), start=1):
        for match in UNFILLED_PLACEHOLDER_PATTERNS.finditer(line):
            issues.append(
                OrganizationalIssue(
                    rule="index_unfilled_placeholder",
                    path="INDEX.md",
                    line=line_no,
                    severity="warning",
                    message=f"Unfilled template placeholder: '{match.group(0)}'",
                    actionable=(
                        "Replace this placeholder with the actual value, "
                        "or remove the comment if not applicable. "
                        "Run `brain79 init` to see the template structure."
                    ),
                )
            )
    return issues


def check_article_structural_sections(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Verify that articles contain required structural H2 sections for their type."""
    from brain79.core.validation import check_missing_sections

    schema = load_active_schema(wiki_root)
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []

    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if (is_index_path(rel_str) or rel_str == "SCHEMA.md") or rel.parts[0] in ("_raw", ".locks", "handoffs"):
            continue

        try:
            content = _snapshot_content(snapshot, md_file)
            meta, _ = _snapshot_parse(snapshot, md_file, content)
            status = str(meta.get("status", "")).lower()
            stability = str(meta.get("stability", "")).lower()
            if status in ("superseded", "deprecated", "rejected", "archived", "legacy") or stability == "legacy":
                continue
            doc_type = meta.get("type")
            if not doc_type:
                continue
            missing = check_missing_sections(content, doc_type, schema=schema)
            if missing:
                missing_str = ", ".join(f"'## {s}'" for s in missing)
                issues.append(
                    OrganizationalIssue(
                        rule="article_missing_required_sections",
                        path=rel_str,
                        line=None,
                        severity="warning",
                        message=f"Article '{rel_str}' is missing required sections for type '{doc_type}': {missing_str}.",
                        actionable=f"Add missing sections ({missing_str}) to '{rel_str}'.",
                    )
                )
        except Exception:
            pass
    return issues


def check_article_backlinks(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Verify that all articles in subfolders have a backlink navigation footer to INDEX.md."""
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []

    schema = load_active_schema(wiki_root)
    active_label = schema.backlink_label
    backlink_markers = tuple(dict.fromkeys((f"[{active_label}]".lower(), *LEGACY_BACKLINK_MARKERS)))

    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if len(rel.parts) <= 1 or (is_index_path(rel_str) or rel_str == "SCHEMA.md") or rel.parts[0] in ("_raw", ".locks", "handoffs"):
            continue

        try:
            content = _snapshot_content(snapshot, md_file)
            meta, body = _snapshot_parse(snapshot, md_file, content)
            status = str(meta.get("status", "")).lower()
            stability = str(meta.get("stability", "")).lower()
            if status in ("superseded", "deprecated", "rejected", "archived", "legacy") or stability == "legacy":
                continue

            stripped_body = body.strip()
            if not stripped_body:
                continue

            masked = _mask_code_fences(body)
            non_empty_masked = [line.strip().lower() for line in masked.splitlines() if line.strip()]
            tail_lines = non_empty_masked[-5:] if non_empty_masked else []

            has_backlink = any(
                any(marker in line for marker in backlink_markers)
                for line in tail_lines
            )

            if not has_backlink:
                issues.append(
                    OrganizationalIssue(
                        rule="article_missing_backlink",
                        path=rel_str,
                        line=None,
                        severity="warning",
                        message=f"Article '{rel_str}' is missing backlink navigation footer to INDEX.md.",
                        actionable=f"Add `[{active_label}](../INDEX.md)` at the end of the article, or rewrite via brain79 to auto-inject it.",
                    )
                )
        except Exception:
            pass
    return issues


def check_documentation_drift(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    workspace_index: WorkspaceIndex | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Verify that articles with `applies_to` frontmatter have not fallen behind workspace code changes."""
    from brain79.core.drift import detect_all_drift

    parsed_snapshot: dict[str, tuple[dict[str, Any], str] | None] | None = None
    if snapshot is not None:
        parsed_snapshot = {}
        for md_file in md_files if md_files is not None else _filter_md_files(wiki_root):
            try:
                rel_str = md_file.relative_to(wiki_root).as_posix()
            except ValueError:
                continue
            entry = snapshot.get(md_file)
            if entry is None:
                continue
            if entry.read_error is not None or entry.parse_error is not None:
                parsed_snapshot[rel_str] = None
            else:
                parsed_snapshot[rel_str] = (entry.meta, entry.body)

    drifts = detect_all_drift(
        wiki_root=wiki_root,
        md_files=md_files,
        workspace_index=workspace_index,
        parsed_snapshot=parsed_snapshot,
    )
    issues: list[OrganizationalIssue] = []

    for d in drifts:
        file_date = d.get("file_date")
        art_date = d.get("article_date")
        if file_date and art_date:
            msg = (
                f"Article '{d['article_path']}' governs '{d['workspace_file']}' "
                f"(modified {file_date}), but article was last updated {art_date}."
            )
        else:
            msg = (
                f"Article '{d['article_path']}' governs '{d['workspace_file']}': "
                f"{d.get('message', 'drift detected')}."
            )

        issues.append(
            OrganizationalIssue(
                rule="documentation_drift_suspected",
                path=d["article_path"],
                line=None,
                severity="info",
                message=msg,
                actionable=(
                    f"Verify accuracy of '{d['article_path']}' against recent changes in "
                    f"'{d['workspace_file']}' and update frontmatter `last_updated`."
                ),
            )
        )
    return issues


def has_non_empty_applies_to(applies: Any) -> bool:
    """Return True if applies_to contains at least one non-empty pattern."""
    if applies is None:
        return False
    if isinstance(applies, str):
        stripped = applies.strip()
        return bool(stripped) and stripped.lower() not in ("none", "null")
    if isinstance(applies, list):
        return any(
            (
                isinstance(item, str)
                and bool(item.strip())
                and item.strip().lower() not in ("none", "null")
            )
            or (not isinstance(item, str) and item is not None and bool(item))
            for item in applies
        )
    return bool(applies)


def is_unanchored_governance_article(
    meta: dict[str, Any],
    schema: Any,
    rel_path: str | None = None,
) -> bool:
    """Return True if an article is an active software architecture/feature doc missing applies_to."""
    if schema is None or getattr(schema, "profile", None) != "software":
        return False
    if rel_path is not None and (
        (is_index_path(rel_path) or rel_path == "SCHEMA.md")
        or rel_path.startswith("_raw/")
        or rel_path.startswith("handoffs/")
    ):
        return False

    status = str(meta.get("status", "")).strip().lower()
    stability = str(meta.get("stability", "")).strip().lower()
    non_active = INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES
    if status in non_active or stability in non_active:
        return False

    doc_type = str(meta.get("type", "")).strip().lower()
    if doc_type not in ("architecture", "feature"):
        return False

    return not has_non_empty_applies_to(meta.get("applies_to"))


def unanchored_governance_message(rel_path: str, doc_type: str) -> str:
    """Return canonical diagnostic message for unanchored_governance_article."""
    return f"Active {doc_type} article '{rel_path}' lacks applies_to governance pattern in frontmatter."


def unanchored_governance_actionable(rel_path: str) -> str:
    """Return canonical remediation hint for unanchored_governance_article."""
    return f"Add 'applies_to: [...]' to frontmatter of '{rel_path}' specifying the code or intra-wiki files it governs."


def build_unanchored_batch_error(offenders: list[tuple[str, str]]) -> Any:
    """Build a single atomic ValidationError enumerating all unanchored governance articles."""
    from brain79.core.validation import ValidationError

    offender_lines = "\n".join(
        f"- {p} ({dt}): {unanchored_governance_actionable(p)}"
        for p, dt in offenders
    )
    return ValidationError(
        rule="unanchored_governance_article",
        path=", ".join(p for p, _ in offenders),
        message=(
            f"Strict-mode pre-flight rejected {len(offenders)} unanchored governance article(s):\n"
            f"{offender_lines}"
        ),
        actionable="Add a non-empty 'applies_to: [...]' list to each listed article's frontmatter (or set status/stability to planned/draft/proposed).",
    )


def check_unanchored_governance(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag strictly active architecture and feature articles missing applies_to in software profile."""
    if not (wiki_root / "SCHEMA.md").is_file():
        return []
    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []

    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []

    for f in files:
        try:
            rel_str = f.relative_to(wiki_root).as_posix()
        except ValueError:
            continue
        if (is_index_path(rel_str) or rel_str == "SCHEMA.md") or rel_str.startswith("_raw/") or rel_str.startswith("handoffs/"):
            continue

        try:
            content = _snapshot_content(snapshot, f)
            meta, _ = _snapshot_parse(snapshot, f, content)
        except Exception:
            continue

        if is_unanchored_governance_article(meta, schema, rel_path=rel_str):
            doc_type = str(meta.get("type", "")).strip().lower()
            issues.append(
                OrganizationalIssue(
                    rule="unanchored_governance_article",
                    path=rel_str,
                    line=None,
                    severity="warning",
                    message=unanchored_governance_message(rel_str, doc_type),
                    actionable=unanchored_governance_actionable(rel_str),
                )
            )

    return issues


def check_applies_to_target_missing(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    workspace_index: WorkspaceIndex | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Emit info issue when an active article's applies_to pattern resolves to 0 files in workspace."""
    from brain79.config import get_project_root
    p_root = (wiki_root.parent or get_project_root()).resolve()
    ws = workspace_index or WorkspaceIndex.build(p_root, wiki_root)

    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []
    active_schema_lint = load_active_schema(wiki_root)
    wiki_rel_lint = resolve_wiki_rel_posix(wiki_root, wiki_root.parent)

    for f in files:
        try:
            rel_str = f.relative_to(wiki_root).as_posix()
        except ValueError:
            continue
        if (is_index_path(rel_str) or rel_str == "SCHEMA.md") or rel_str.startswith("_raw/") or rel_str.startswith("handoffs/"):
            continue

        try:
            content = _snapshot_content(snapshot, f)
            meta, _ = _snapshot_parse(snapshot, f, content)
        except Exception:
            continue

        status = str(meta.get("status", "")).lower()
        stability = str(meta.get("stability", "")).lower()
        non_active = INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES
        if status in non_active or stability in non_active:
            continue

        applies = meta.get("applies_to")
        if applies:
            patterns = [str(x) for x in applies] if isinstance(applies, list) else [str(applies)]
            for pat in patterns:
                if is_root_wide_md_wildcard(pat, wiki_rel=wiki_rel_lint):
                    issues.append(
                        OrganizationalIssue(
                            rule="applies_to_target_missing",
                            path=rel_str,
                            line=None,
                            severity="info",
                            message=f"applies_to pattern '{pat}' is a root-wide wildcard.",
                            actionable=f"Scope the pattern to a section or explicit files in '{rel_str}'.",
                        )
                    )
                    continue
                matches = ws.find_matching_files([pat])
                if not matches and not is_intra_wiki_section_wildcard(pat, active_schema_lint, wiki_rel=wiki_rel_lint):
                    issues.append(
                        OrganizationalIssue(
                            rule="applies_to_target_missing",
                            path=rel_str,
                            line=None,
                            severity="info",
                            message=f"applies_to pattern '{pat}' does not match any file in workspace index.",
                            actionable=f"Verify that governed files exist or update applies_to pattern in '{rel_str}'.",
                        )
                    )

    return issues


def check_shared_leaf_targets(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    workspace_index: WorkspaceIndex | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag overlapping governance targets among active sibling articles without supersedes or allow_overlapping_governance."""
    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []

    p_root = wiki_root.parent
    wiki_rel_shared = resolve_wiki_rel_posix(wiki_root, p_root)
    ws = workspace_index or WorkspaceIndex.build(p_root, wiki_root)
    files = md_files if md_files is not None else _filter_md_files(wiki_root)

    target_to_articles: dict[str, list[tuple[str, dict[str, Any]]]] = {}

    non_active = INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES

    for md_p in files:
        rel_str = md_p.relative_to(wiki_root).as_posix()
        if (
            (is_index_path(rel_str) or rel_str == "SCHEMA.md")
            or rel_str.startswith("_raw/")
            or rel_str.startswith("handoffs/")
        ):
            continue
        try:
            content = _snapshot_content(snapshot, md_p)
            meta, _ = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue

        status = str(meta.get("status", "")).lower()
        stability = str(meta.get("stability", "")).lower()
        if status in non_active or stability in non_active:
            continue
        if meta.get("allow_overlapping_governance") is True:
            continue

        applies = meta.get("applies_to")
        if not applies:
            continue
        patterns = [str(x) for x in applies] if isinstance(applies, list) else [str(applies)]

        # Exclude umbrella articles (those governing intra-wiki articles or .md files)
        if any(f"{wiki_rel_shared}/" in p or p.endswith(".md") for p in patterns):
            continue

        for pat in patterns:
            matched = ws.find_matching_files([pat])
            for m in matched:
                if m.startswith(f"{wiki_rel_shared}/") or m.startswith(".git/") or m == wiki_rel_shared:
                    continue
                target_to_articles.setdefault(m, []).append((rel_str, meta))

    issues: list[OrganizationalIssue] = []
    seen_pairs: set[tuple[str, str]] = set()

    for target, articles in sorted(target_to_articles.items()):
        if len(articles) <= 1:
            continue
        for i, (art_a, meta_a) in enumerate(articles):
            for art_b, meta_b in articles[i + 1:]:
                # Sibling leaf articles must share the same document type
                if meta_a.get("type") != meta_b.get("type"):
                    continue

                supersedes_a = {str(x).strip().lstrip("/") for x in (meta_a.get("supersedes") or [])}
                supersedes_b = {str(x).strip().lstrip("/") for x in (meta_b.get("supersedes") or [])}
                related_a = {str(x).strip().lstrip("/") for x in (meta_a.get("related") or [])}
                related_b = {str(x).strip().lstrip("/") for x in (meta_b.get("related") or [])}

                if (
                    art_b in supersedes_a
                    or art_a in supersedes_b
                    or art_b in related_a
                    or art_a in related_b
                ):
                    continue

                pair_key = (art_a, target)
                if pair_key not in seen_pairs:
                    seen_pairs.add(pair_key)
                    issues.append(
                        OrganizationalIssue(
                            rule="shared_target_in_leaf_article",
                            path=art_a,
                            line=None,
                            severity="info",
                            message=f"Shared workspace file '{target}' is also governed by sibling article '{art_b}'.",
                            actionable="Consider delegating transversal platform files to an umbrella architecture article or declare allow_overlapping_governance: true.",
                        )
                    )

    return issues


SOURCE_CODE_EXTENSIONS = (
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".go",
    ".rs",
    ".rb",
    ".java",
    ".c",
    ".cpp",
    ".cs",
    ".php",
)


def _is_coverage_excluded(
    path: str,
    schema: Any,
    wiki_rel: str,
    ws: WorkspaceIndex,
    brain_parents: set[str],
) -> bool:
    """Return True iff the C-23 exclusion predicate excludes this candidate path."""
    if not getattr(schema, "coverage_exclude_present", False):
        return False
    for raw_pat in getattr(schema, "coverage_exclude", []) or []:
        pat = normalize_posix_input(raw_pat).strip().lstrip("/")
        if pat.startswith("./"):
            pat = pat[2:]
        if pat == "**":
            return True
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if any(ch in prefix for ch in "*?["):
                if match_applies_to_pattern(
                    pat,
                    path,
                    known_dirs=ws.known_dirs,
                    known_wiki_prefixes=ws.known_wiki_prefixes,
                    wiki_rel_posix=wiki_rel,
                ):
                    return True
            elif path == prefix or path.startswith(prefix + "/"):
                return True
        elif match_applies_to_pattern(
            pat,
            path,
            known_dirs=ws.known_dirs,
            known_wiki_prefixes=ws.known_wiki_prefixes,
            wiki_rel_posix=wiki_rel,
        ):
            return True
    parts = path.split("/")
    for idx in range(1, len(parts)):
        if "/".join(parts[:idx]) in brain_parents:
            return True
    return False


def _coverage_candidate_paths(ws: WorkspaceIndex, schema: Any, wiki_rel: str) -> list[str]:
    """Return the shared C-24 source-coverage universe over the workspace index."""
    brain_parents: set[str] = set()
    if getattr(schema, "coverage_exclude_present", False):
        for raw in ws.all_paths:
            parts = raw.replace("\\", "/").strip().lstrip("/").split("/")
            if ".brain-79" in parts:
                brain_idx = parts.index(".brain-79")
                if brain_idx > 0:
                    brain_parents.add("/".join(parts[:brain_idx]))
        # On-disk detection: empty/untracked nested wiki dirs have no
        # workspace paths, so probe each ancestor directory directly.
        ancestor_dirs: set[str] = set()
        for raw in ws.all_paths:
            parts = raw.replace("\\", "/").strip().lstrip("/").split("/")
            for jdx in range(1, len(parts)):
                ancestor_dirs.add("/".join(parts[:jdx]))
        for ancestor in ancestor_dirs:
            if (ws.project_root / ancestor / ".brain-79").is_dir():
                brain_parents.add(ancestor)
    excluded_prefixes = (
        f"{wiki_rel}/",
        ".git/",
        "tests/",
        "test/",
        "scripts/",
        ".venv/",
        "node_modules/",
    )
    candidates: list[str] = []
    for path_str in sorted(ws.all_paths):
        posix_p = path_str.replace("\\", "/").strip().lstrip("/")
        if posix_p == wiki_rel or posix_p.startswith(excluded_prefixes):
            continue
        if not any(posix_p.endswith(ext) for ext in SOURCE_CODE_EXTENSIONS):
            continue
        base_name = posix_p.split("/")[-1]
        if (
            base_name.startswith("test_")
            or base_name.endswith("_test.py")
            or base_name.endswith(".test.js")
            or base_name.endswith(".spec.js")
            or base_name.endswith(".test.ts")
            or base_name.endswith(".spec.ts")
        ):
            continue
        if _is_coverage_excluded(posix_p, schema, wiki_rel, ws, brain_parents):
            continue
        candidates.append(posix_p)
    return candidates


def check_uncovered_source_files(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    workspace_index: WorkspaceIndex | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag source code files in the workspace not covered by any active applies_to frontmatter."""
    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []

    p_root = wiki_root.parent
    ws = workspace_index or WorkspaceIndex.build(p_root, wiki_root)
    files = md_files if md_files is not None else _filter_md_files(wiki_root)

    governed_files: set[str] = set()

    for md_p in files:
        rel_str = md_p.relative_to(wiki_root).as_posix()
        if (
            (is_index_path(rel_str) or rel_str == "SCHEMA.md")
            or rel_str.startswith("_raw/")
            or rel_str.startswith("handoffs/")
        ):
            continue
        try:
            content = _snapshot_content(snapshot, md_p)
            meta, _ = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue

        status = str(meta.get("status", "")).lower()
        stability = str(meta.get("stability", "")).lower()
        if status in INACTIVE_STATUSES or stability in INACTIVE_STATUSES:
            continue

        applies = meta.get("applies_to")
        if not applies:
            continue
        patterns = [str(x) for x in applies] if isinstance(applies, list) else [str(applies)]
        for pat in patterns:
            matched = ws.find_matching_files([pat])
            governed_files.update(matched)

    issues: list[OrganizationalIssue] = []

    wiki_rel_cov = resolve_wiki_rel_posix(wiki_root, wiki_root.parent)
    for posix_p in _coverage_candidate_paths(ws, schema, wiki_rel_cov):
        if posix_p not in governed_files:
            issues.append(
                OrganizationalIssue(
                    rule="uncovered_source_files",
                    path=posix_p,
                    line=None,
                    severity="info",
                    message=f"Source file '{posix_p}' is not governed by any active feature or architecture article.",
                    actionable=f"Declare '{posix_p}' in the applies_to frontmatter of a governing architecture or feature article.",
                )
            )

    return issues


def check_architectural_decision_deficit(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag software projects with >= 3 feature/architecture articles but zero active ADRs."""
    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []

    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    feat_arch_count = 0
    active_adr_count = 0

    for md_p in files:
        rel_str = md_p.relative_to(wiki_root).as_posix()
        if (
            (is_index_path(rel_str) or rel_str == "SCHEMA.md")
            or rel_str.startswith("_raw/")
            or rel_str.startswith("handoffs/")
        ):
            continue
        try:
            content = _snapshot_content(snapshot, md_p)
            meta, _ = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue

        doc_type = str(meta.get("type", "")).strip()
        status = str(meta.get("status", "")).lower()
        stability = str(meta.get("stability", "")).lower()
        if status in INACTIVE_STATUSES or stability in INACTIVE_STATUSES:
            continue

        if doc_type in ("feature", "architecture"):
            feat_arch_count += 1
        elif doc_type == "decision":
            active_adr_count += 1

    if feat_arch_count >= 3 and active_adr_count == 0:
        return [
            OrganizationalIssue(
                rule="architectural_decision_deficit",
                path="decisions",
                line=None,
                severity="info",
                message=f"Project wiki has {feat_arch_count} active feature/architecture articles but zero architectural decision records (ADRs).",
                actionable="Record key technical decisions, trade-offs, and state models under decisions/adr-*.md.",
            )
        ]

    return []


def check_git_repository(
    wiki_root: Path,
    project_root: Path | None = None,
) -> list[OrganizationalIssue]:
    """Flag software profile wiki lacking an active git repository."""
    from brain79.core.git_workspace import is_git_workspace

    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []

    p_root = project_root or wiki_root.parent
    if not is_git_workspace(p_root):
        return [
            OrganizationalIssue(
                rule="missing_git_repository",
                path=".",
                line=None,
                severity="info",
                message="Software profile wiki is not inside a git repository.",
                actionable="Initialize git via `git init` to enable code digest mutation tracking and pre-commit hooks.",
            )
        ]
    return []


def check_temporal_contamination(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag temporal project management markers in living manuals (features, architecture, product)."""
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []

    living_dirs = ("features", "architecture", "product")

    for md_p in files:
        rel_str = md_p.relative_to(wiki_root).as_posix()
        if (
            (is_index_path(rel_str) or rel_str == "SCHEMA.md")
            or rel_str.startswith("_raw/")
            or rel_str.startswith("handoffs/")
        ):
            continue

        parts = rel_str.split("/")
        top_dir = parts[0]
        if top_dir not in living_dirs:
            continue

        # Roadmaps are by definition milestone schedules and exempt
        if "roadmap" in rel_str.lower():
            continue

        try:
            content = _snapshot_content(snapshot, md_p)
            meta, body = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue

        status = str(meta.get("status", "")).lower()
        stability = str(meta.get("stability", "")).lower()
        # Inactive / archived articles are historical records and exempt
        if status in INACTIVE_STATUSES or stability in INACTIVE_STATUSES:
            continue

        # 1. Check frontmatter summary
        summary = str(meta.get("summary") or "")
        m_summary = TEMPORAL_MILESTONE_REGEX.search(summary)
        if m_summary:
            issues.append(
                OrganizationalIssue(
                    rule="temporal_contamination_in_summary",
                    path=rel_str,
                    line=None,
                    severity="warning",
                    message=f"Living manual summary contains temporal project management marker '{m_summary.group(0)}'.",
                    actionable="Remove temporal milestone tags from summary. Living manuals must describe software capabilities evergreenly.",
                )
            )

        # 2. Check title (H1) and headings (H2/H3)
        body_masked = _mask_code_fences(body)
        is_shipped = status == "shipped" or stability == "stable"

        for line_no, raw_line in enumerate(body_masked.splitlines(), start=1):
            line = raw_line.strip()
            if line.startswith("# "):
                title_text = line[2:].strip()
                m_title = TEMPORAL_MILESTONE_REGEX.search(title_text)
                if m_title:
                    issues.append(
                        OrganizationalIssue(
                            rule="temporal_contamination_in_title",
                            path=rel_str,
                            line=line_no,
                            severity="warning",
                            message=f"Living manual title contains temporal project management marker '{m_title.group(0)}'.",
                            actionable="Remove temporal milestone tags (e.g. '(Phase X)') from title. Record release delivery in changelog/ instead.",
                        )
                    )
                if is_shipped:
                    m_spec = SHIPPED_SPECIFICATION_REGEX.search(title_text)
                    if m_spec:
                        issues.append(
                            OrganizationalIssue(
                                rule="shipped_specification_title",
                                path=rel_str,
                                line=line_no,
                                severity="warning",
                                message="Shipped living manual title contains 'specification'.",
                                actionable="Rename title to describe active capability directly (e.g. 'Feature — Subsystem') rather than a specification.",
                            )
                        )
            elif line.startswith("## ") or line.startswith("### "):
                heading_text = line.lstrip("#").strip()
                m_heading = TEMPORAL_MILESTONE_REGEX.search(heading_text)
                if m_heading:
                    issues.append(
                        OrganizationalIssue(
                            rule="temporal_contamination_in_heading",
                            path=rel_str,
                            line=line_no,
                            severity="warning",
                            message=f"Living manual heading contains temporal project management marker '{m_heading.group(0)}'.",
                            actionable="Remove temporal milestone tags from heading. Keep living manual structure timeless.",
                        )
                    )

    return issues


APPEND_ONLY_DISTILLATION_SCAR_PATTERN = (
    r"^\s*(?:[-*+]\s*)?(SPEC-[0-9A-Za-z][0-9A-Za-z-]*\b[^.\n]{0,120}"
    r"\b(?:stage|distillation|closure|fix|refinement|shipped|release|s\d|q-\d|phase\s+\d+)\b"
    r"|Phase\s+\d+(?:\.\d+)?\b[^.\n]{0,120}\b(?:closure|fix|distillation|stage|s\d)\b"
    r"|fix-s\d|release mechanics\b)"
    r"|\bdigests?\s+(?:are\s+)?restamped\b|\brestamped by\b"
    r"|added public symbol '|changed public signature for '"
    r"|has unresolved drift targeting"
    r"|\bfix-s\d+-c\d+\b"
)
APPEND_ONLY_DISTILLATION_SCAR_REGEX = re.compile(
    APPEND_ONLY_DISTILLATION_SCAR_PATTERN, re.IGNORECASE
)


def check_append_only_distillation_scar(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag append-only distillation scars in living manuals and decisions (C-1 to C-5)."""
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []
    scar_dirs = {"product", "architecture", "features", "decisions"}

    for md_p in files:
        try:
            rel_str = md_p.relative_to(wiki_root).as_posix()
        except ValueError:
            continue
        if (
            (is_index_path(rel_str) or rel_str == "SCHEMA.md")
            or rel_str.startswith("_raw/")
            or rel_str.startswith("handoffs/")
        ):
            continue
        parts = rel_str.split("/")
        if not parts or parts[0] not in scar_dirs:
            continue

        try:
            content = _snapshot_content(snapshot, md_p)
            meta, body = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue

        status = str(meta.get("status", "") or "").strip().lower()
        stability = str(meta.get("stability", "") or "").strip().lower()
        if status in INACTIVE_STATUSES or stability in INACTIVE_STATUSES:
            continue

        body_masked = _mask_code_fences(body)
        for line_no, raw_line in enumerate(body_masked.splitlines(), start=1):
            if raw_line.strip().startswith("#"):
                continue
            if APPEND_ONLY_DISTILLATION_SCAR_REGEX.search(raw_line):
                issues.append(
                    OrganizationalIssue(
                        rule="append_only_distillation_scar",
                        path=rel_str,
                        line=line_no,
                        severity="error",
                        message=f"Append-only distillation scar detected: `{raw_line[:80].strip()}`",
                        actionable="Integrate the fact into the owning section in evergreen prose and delete the process note.",
                    )
                )
    return issues


def check_legacy_frontmatter_digest(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Emit INFO advisory when drift.lock exists alongside legacy frontmatter digest keys."""
    if not (wiki_root / "drift.lock").is_file():
        return []
    issues: list[OrganizationalIssue] = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if (is_index_path(rel_str) or rel_str == "SCHEMA.md") or (rel.parts and rel.parts[0] in ("_raw", ".locks")):
            continue
        try:
            content = _snapshot_content(snapshot, md_file)
            if not content.startswith("---\n"):
                continue
            meta, _ = _snapshot_parse(snapshot, md_file, content)
        except Exception:
            continue
        if meta and ("applies_to_digest" in meta or "applies_to_count" in meta):
            issues.append(
                OrganizationalIssue(
                    rule="legacy_frontmatter_digest",
                    path=rel_str,
                    line=1,
                    severity="info",
                    message="Article still carries legacy frontmatter drift digest keys alongside .brain-79/drift.lock.",
                    actionable="Run `brain79 migrate --apply` to strip legacy frontmatter digest keys.",
                )
            )
    return issues


def check_missing_foundational_articles(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag software wikis with corpus articles but no foundational product/architecture anchor."""
    if not (wiki_root / "SCHEMA.md").is_file():
        return []
    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    wiki_rel = resolve_wiki_rel_posix(wiki_root, wiki_root.parent)
    has_product_anchor = False
    has_architecture_anchor = False
    software_corpus_count = 0
    active_feature_count = 0
    for md_p in files:
        try:
            rel_str = md_p.relative_to(wiki_root).as_posix()
            if md_p.is_symlink() or md_p.stat().st_size <= 0:
                continue
        except (ValueError, OSError):
            continue
        rel = md_p.relative_to(wiki_root)
        if is_index_path(rel_str) or rel_str == "SCHEMA.md" or (rel.parts and rel.parts[0] in ("_raw", ".locks", "handoffs")):
            continue
        try:
            content = _snapshot_content(snapshot, md_p)
            meta, _ = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue
        doc_type = str(meta.get("type") or infer_type_for_path(rel_str, schema=schema) or "").strip().lower()
        if doc_type == "product" and is_non_retired(meta):
            has_product_anchor = True
        if doc_type == "architecture" and is_non_retired(meta):
            has_architecture_anchor = True
        if doc_type in ("feature", "decision", "architecture", "changelog") and is_corpus_active(meta):
            software_corpus_count += 1
        if doc_type == "feature" and is_corpus_active(meta):
            active_feature_count += 1
    issues: list[OrganizationalIssue] = []
    severity = schema.foundational_anchor_severity
    if not has_product_anchor and software_corpus_count >= 1:
        issues.append(OrganizationalIssue(
            rule="missing_foundational_article",
            path="product",
            line=None,
            severity=severity,
            message=f"Software wiki has {software_corpus_count} active software article(s) but zero foundational product articles.",
            actionable=f"Create 'product/overview.md' (type: product) with 'applies_to: [\"{wiki_rel}/features/*.md\"]' summarizing project vision, domain scope, and capabilities.",
        ))
    if not has_architecture_anchor and active_feature_count >= 1:
        issues.append(OrganizationalIssue(
            rule="missing_foundational_article",
            path="architecture",
            line=None,
            severity=severity,
            message=f"Software wiki has {active_feature_count} active feature article(s) but zero foundational architecture articles.",
            actionable="Create 'architecture/overview.md' (type: architecture) documenting system structure, components, and boundaries.",
        ))
    return issues


def check_unanchored_product_articles(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag an unanchored primary product article (primary-only, R-4.1)."""
    if not (wiki_root / "SCHEMA.md").is_file():
        return []
    schema = load_active_schema(wiki_root)
    if schema.profile != "software":
        return []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    wiki_rel = resolve_wiki_rel_posix(wiki_root, wiki_root.parent)
    active_products: list[tuple[str, dict[str, Any]]] = []
    for md_p in files:
        try:
            rel_str = md_p.relative_to(wiki_root).as_posix()
            if md_p.is_symlink() or md_p.stat().st_size <= 0:
                continue
        except (ValueError, OSError):
            continue
        rel = md_p.relative_to(wiki_root)
        if is_index_path(rel_str) or rel_str == "SCHEMA.md" or (rel.parts and rel.parts[0] in ("_raw", ".locks", "handoffs")):
            continue
        try:
            content = _snapshot_content(snapshot, md_p)
            meta, _ = _snapshot_parse(snapshot, md_p, content)
        except Exception:
            continue
        doc_type = str(meta.get("type") or infer_type_for_path(rel_str, schema=schema) or "").strip().lower()
        if doc_type == "product" and is_strictly_active(meta):
            active_products.append((rel_str, meta))
    if not active_products:
        return []

    def _patterns(meta: dict[str, Any]) -> list[str]:
        applies_val = meta.get("applies_to")
        if isinstance(applies_val, list):
            return [str(x) for x in applies_val if isinstance(x, str) and x.strip()]
        if isinstance(applies_val, str) and applies_val.strip():
            return [applies_val]
        return []

    for _rel_p, meta_p in active_products:
        if any(section_wildcard_dir(pat, schema, wiki_rel=wiki_rel) == "features" for pat in _patterns(meta_p)):
            return []
    by_rel = dict(active_products)
    primary_rel = select_primary_product_anchor(wiki_root, schema)
    if primary_rel is not None and primary_rel in by_rel and has_non_empty_applies_to(by_rel[primary_rel].get("applies_to")):
        return []
    target_rel = primary_rel if (primary_rel is not None and primary_rel in by_rel) else active_products[0][0]
    return [
        OrganizationalIssue(
            rule="unanchored_product_article",
            path=target_rel,
            line=None,
            severity=schema.foundational_anchor_severity,
            message=f"Primary product article '{target_rel}' lacks an applies_to umbrella governance pattern in frontmatter.",
            actionable=f"Add 'applies_to: [\"{wiki_rel}/features/*.md\"]' to '{target_rel}' or run 'brain79 migrate --apply' to anchor it safely.",
        )
    ]


def _check_roadmap_inter_section_wildcards(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Flag roadmap articles whose section wildcards govern other sections."""
    schema = load_active_schema(wiki_root)
    wiki_rel = resolve_wiki_rel_posix(wiki_root, wiki_root.parent)
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    issues: list[OrganizationalIssue] = []
    for md_file in files:
        if not md_file.name.lower().startswith("roadmap"):
            continue
        rel = md_file.relative_to(wiki_root)
        rel_str = rel.as_posix()
        if is_index_path(rel_str) or rel_str == "SCHEMA.md":
            continue
        own_section = rel.parts[0] if len(rel.parts) > 1 else ""
        try:
            content = _snapshot_content(snapshot, md_file)
            meta, _ = _snapshot_parse(snapshot, md_file, content)
        except Exception:
            continue
        applies = meta.get("applies_to")
        if not applies:
            continue
        patterns = [str(x) for x in applies] if isinstance(applies, list) else [str(applies)]
        for pat in patterns:
            wildcard_dir = section_wildcard_dir(pat, schema, wiki_rel=wiki_rel)
            if wildcard_dir is not None and wildcard_dir != own_section:
                issues.append(
                    OrganizationalIssue(
                        rule="roadmap_inter_section_wildcard",
                        path=rel_str,
                        line=None,
                        severity="error",
                        message=f"Roadmap article '{rel_str}' governs section '{wildcard_dir}' via pattern '{pat}', outside its own section '{own_section}'.",
                        actionable="Scope the roadmap pattern to its own section or to explicit paths.",
                    )
                )
    return issues


def check_feature_version_bound(
    wiki_root: Path,
    md_files: list[Path] | None = None,
    snapshot: dict[Path, _LintSnapshotEntry] | None = None,
) -> list[OrganizationalIssue]:
    """Bound `type: feature` versions by semver format and the package `__version__`."""
    marker = wiki_root.resolve().parent / "src" / "brain79" / "__init__.py"
    if not marker.is_file():
        return []
    try:
        marker_text = marker.read_text(encoding="utf-8")
    except OSError:
        return []
    ver_match = re.search(
        r'^__version__\s*=\s*["\']([^"\']+)["\']', marker_text, re.MULTILINE
    )
    if not ver_match:
        return []
    pkg_version = ver_match.group(1)
    if not re.fullmatch(r"\d+\.\d+\.\d+", pkg_version):
        return []
    pkg_tuple = tuple(int(x) for x in pkg_version.split("."))

    issues: list[OrganizationalIssue] = []
    files = md_files if md_files is not None else _filter_md_files(wiki_root)
    for md_file in files:
        try:
            rel = md_file.relative_to(wiki_root)
        except ValueError:
            continue
        rel_str = rel.as_posix()
        if is_index_path(rel_str) or rel_str == "SCHEMA.md" or rel.parts[0] in ("_raw", ".locks", ".cache"):
            continue
        try:
            content = _snapshot_content(snapshot, md_file)
            meta, _ = _snapshot_parse(snapshot, md_file, content)
        except Exception:
            continue
        if meta.get("type") != "feature":
            continue
        raw_version = meta.get("version")
        if raw_version is None:
            continue
        version = str(raw_version).strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            issues.append(
                OrganizationalIssue(
                    rule="feature_version_invalid",
                    path=rel_str,
                    line=1,
                    severity="error",
                    message=f"Feature version '{version}' is not valid semantic version (expected MAJOR.MINOR.PATCH).",
                    actionable="Set frontmatter `version` to a numeric MAJOR.MINOR.PATCH value.",
                )
            )
            continue
        if tuple(int(x) for x in version.split(".")) > pkg_tuple:
            issues.append(
                OrganizationalIssue(
                    rule="feature_version_exceeds_package",
                    path=rel_str,
                    line=1,
                    severity="error",
                    message=f"Feature version '{version}' exceeds package version '{pkg_version}'.",
                    actionable=f"Set frontmatter `version` to at most '{pkg_version}'.",
                )
            )
    return issues


def lint_organizational(
    wiki_root: Path,
    *,
    workspace_index: WorkspaceIndex | None = None,
) -> list[OrganizationalIssue]:
    """Run all organizational health checks on the wiki."""
    p_root = wiki_root.parent
    ws = workspace_index if workspace_index is not None else WorkspaceIndex.build(p_root, wiki_root)
    md_files = _filter_md_files(wiki_root)
    snapshot = _build_lint_snapshot(md_files)
    issues: list[OrganizationalIssue] = []
    issues.extend(check_git_repository(wiki_root))
    issues.extend(check_index_size(wiki_root))
    issues.extend(check_frontmatter_consistency(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_feature_version_bound(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_type_location_mismatch(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_decision_leakage(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_technical_debt_leakage(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_article_atomicity(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_prohibited_content(wiki_root))
    issues.extend(check_navigation_freshness(wiki_root))
    issues.extend(check_index_desync(wiki_root))
    issues.extend(check_legacy_articles(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_force_skipped_articles(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_unfilled_placeholders(wiki_root))
    issues.extend(check_article_structural_sections(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_article_backlinks(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_documentation_drift(wiki_root, md_files=md_files, workspace_index=ws, snapshot=snapshot))
    issues.extend(check_unanchored_governance(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_applies_to_target_missing(wiki_root, md_files=md_files, workspace_index=ws, snapshot=snapshot))
    issues.extend(check_shared_leaf_targets(wiki_root, md_files=md_files, workspace_index=ws, snapshot=snapshot))
    issues.extend(check_architectural_decision_deficit(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_missing_foundational_articles(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_unanchored_product_articles(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(_check_roadmap_inter_section_wildcards(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_uncovered_source_files(wiki_root, md_files=md_files, workspace_index=ws, snapshot=snapshot))
    issues.extend(check_temporal_contamination(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_append_only_distillation_scar(wiki_root, md_files=md_files, snapshot=snapshot))
    issues.extend(check_legacy_frontmatter_digest(wiki_root, md_files=md_files, snapshot=snapshot))
    return issues


def generate_extraction_suggestions(wiki_root: Path) -> str:
    """Generate extraction suggestions for INDEX.md content blocks."""
    index_path = wiki_root / "INDEX.md"
    if not index_path.exists():
        return "INDEX.md not found."

    content = index_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = content.splitlines()
    suggestions: list[str] = ["## Suggested Extractions from INDEX.md", ""]

    current_h2 = ""
    block_lines: list[tuple[int, str]] = []

    for line_no, line in enumerate(lines, start=1):
        if line.startswith("## "):
            current_h2 = line[3:].strip()
            continue

        if (
            DECISION_BULLET_STRICT.search(line)
            or DECISION_HEADER_STRICT.search(line)
            or current_h2 not in INDEX_ALLOWED_H2
        ) and line.strip():
            block_lines.append((line_no, line))

    if not block_lines:
        suggestions.append("No non-standard or decision content detected in INDEX.md.")
    else:
        suggestions.append(f"Detected {len(block_lines)} candidate line(s) for extraction:")
        for line_no, line in block_lines[:10]:
            suggestions.append(f"  - Line {line_no}: `{line[:80].strip()}`")
            suggestions.append("    Suggested path: decisions/extracted_decision.md")
            suggestions.append("    Suggested type: decision")

    return "\n".join(suggestions)
