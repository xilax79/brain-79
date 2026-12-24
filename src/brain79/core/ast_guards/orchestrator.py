"""Language-agnostic Guard C orchestrator for AST public-API verification."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from brain79.core.frontmatter import FrontmatterError, ValidationError, parse_frontmatter
from brain79.core.git_ops import (
    GitError,
    GitSessionCache,
    GitTimeoutError,
    NotAGitRepoError,
    git_first_parent_log,
    git_rev_parse_head,
    git_show_blob,
)
from brain79.core.locks import normalize_wiki_rel_path, rel_posix

MAX_AST_SOURCE_BYTES = 2_097_152


def _extract_fm_digest(blob_text: str | None) -> str | None:
    if blob_text is None:
        return None
    try:
        meta, _ = parse_frontmatter(blob_text)
    except (FrontmatterError, Exception):
        return None
    val = meta.get("applies_to_digest")
    if isinstance(val, str) and val.strip():
        return val.strip()
    return None


def resolve_article_baseline_commit(
    project_root: Path,
    wiki_rel: str,
    rel_article: str,
    *,
    max_commits: int = 50,
    timeout: float = 2.0,
    git_cache: GitSessionCache | None = None,
) -> str | None:
    """Resolve the baseline Git commit for Guard C using bounded first-parent walks.

    Skips pure migration commits and volatile-only Markdown edits while anchoring on
    substantive article updates or non-migration drift.lock verification updates.
    """
    from brain79.core.drift import (
        DRIFT_LOCK_FILENAME,
        compute_wiki_article_digest,
        parse_drift_lock_text,
    )

    p_root = project_root.resolve()
    clean_art = normalize_wiki_rel_path(rel_article)
    rel_wiki_path = f"{wiki_rel}/{clean_art}"
    lock_rel_path = f"{wiki_rel}/{DRIFT_LOCK_FILENAME}"

    def _load_lock_at(rev: str | None) -> dict[str, Any] | None:
        if rev is None:
            return None
        raw = git_show_blob(p_root, rev, lock_rel_path, timeout=timeout, cache=git_cache)
        if raw is None:
            return None
        try:
            return parse_drift_lock_text(raw, allow_empty=False)
        except ValidationError:
            return None

    def _effective_prev_digest(parent_rev: str | None) -> str | None:
        if parent_rev is None:
            return None
        p_lock = _load_lock_at(parent_rev)
        if p_lock is not None:
            p_entry = p_lock.get("articles", {}).get(clean_art)
            if isinstance(p_entry, dict) and p_entry.get("conflict") is not True:
                dig = p_entry.get("digest")
                if isinstance(dig, str) and dig:
                    return dig
        p_md = git_show_blob(p_root, parent_rev, rel_wiki_path, timeout=timeout, cache=git_cache)
        return _extract_fm_digest(p_md)

    def _is_substantive_md_change(c_md: str | None, p_rev: str | None) -> bool:
        if c_md is None:
            return False
        if p_rev is None:
            return True
        p_md = git_show_blob(p_root, p_rev, rel_wiki_path, timeout=timeout, cache=git_cache)
        if p_md is None:
            return True
        return compute_wiki_article_digest(c_md) != compute_wiki_article_digest(p_md)

    def _is_legacy_fm_update(c_md: str | None, p_rev: str | None) -> bool:
        c_fm = _extract_fm_digest(c_md)
        if not c_fm:
            return False
        if p_rev is None:
            return True
        p_md = git_show_blob(p_root, p_rev, rel_wiki_path, timeout=timeout, cache=git_cache)
        return c_fm != _extract_fm_digest(p_md)

    # Pass 1: combined bounded first-parent walk over drift.lock and rel_article
    pass1 = git_first_parent_log(
        p_root,
        [lock_rel_path, rel_wiki_path],
        max_commits=max_commits,
        timeout=timeout,
        cache=git_cache,
    )
    for c_rev, p_rev in pass1:
        c_md = git_show_blob(p_root, c_rev, rel_wiki_path, timeout=timeout, cache=git_cache)
        # Rule 1: substantive .md change
        if _is_substantive_md_change(c_md, p_rev):
            return c_rev

        # Rule 2: non-migration drift.lock digest change
        c_lock = _load_lock_at(c_rev)
        c_entry = c_lock.get("articles", {}).get(clean_art) if c_lock is not None else None
        if isinstance(c_entry, dict) and c_entry.get("conflict") is not True:
            c_dig = c_entry.get("digest")
            if isinstance(c_dig, str) and c_dig and c_dig != _effective_prev_digest(p_rev):
                return c_rev

        # Rule 3: legacy frontmatter digest update when absent from drift.lock
        if c_entry is None and _is_legacy_fm_update(c_md, p_rev):
            return c_rev

    # Pass 2: article-only fallback walk when busy drift.lock pushes article history past 50 commits
    pass2 = git_first_parent_log(
        p_root,
        [rel_wiki_path],
        max_commits=max_commits,
        timeout=timeout,
        cache=git_cache,
    )
    for c_rev, p_rev in pass2:
        c_md = git_show_blob(p_root, c_rev, rel_wiki_path, timeout=timeout, cache=git_cache)
        if _is_substantive_md_change(c_md, p_rev):
            return c_rev
        c_lock = _load_lock_at(c_rev)
        c_entry = c_lock.get("articles", {}).get(clean_art) if c_lock is not None else None
        if c_entry is None and _is_legacy_fm_update(c_md, p_rev):
            return c_rev

    if pass2:
        return pass2[-1][0]
    if pass1:
        return pass1[-1][0]
    try:
        return git_rev_parse_head(p_root, timeout=timeout, cache=git_cache)
    except GitTimeoutError:
        raise
    except GitError as exc:
        # Empty repositories have no HEAD to anchor on: unresolvable baseline.
        if "unknown revision" in str(exc) or "ambiguous argument" in str(exc):
            return None
        raise


def _resolve_contained_path(project_root: Path, rel_posix_path: str) -> Path:
    p_root = project_root.resolve()
    candidate = (p_root / rel_posix_path).resolve()
    if not candidate.is_relative_to(p_root):
        raise ValueError(
            f"Path '{rel_posix_path}' resolves outside project root '{p_root}' (resolved: '{candidate}')."
        )
    return candidate


def _normalize_guard_c_body(body: str) -> str:
    """Strip backticks and collapse whitespace runs in an article body (C-5)."""
    return " ".join(body.replace("`", "").split())


def _capture_balanced_parens(text: str, open_idx: int) -> str | None:
    """Capture the segment up to the matching close paren, quote-aware (C-5)."""
    depth = 0
    quote: str | None = None
    escaped = False
    for idx in range(open_idx, len(text)):
        ch = text[idx]
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : idx]
    return None


def _split_top_level_commas(segment: str) -> list[str]:
    """Split a parameter segment on top-level commas, bracket/quote-aware (C-5)."""
    parts: list[str] = []
    depth = 0
    quote: str | None = None
    escaped = False
    start = 0
    for idx, ch in enumerate(segment):
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(segment[start:idx])
            start = idx + 1
    parts.append(segment[start:])
    return parts


def _param_name_from_part(part: str) -> str | None:
    """Extract the leading parameter name from one documented part (C-5)."""
    text = part.strip()
    if text in ("", "*", "/"):
        return None
    if text.startswith("**"):
        text = text[2:].lstrip()
    elif text.startswith("*") or text.startswith("/"):
        text = text[1:].lstrip()
    if text in ("", "*", "/"):
        return None
    depth = 0
    quote: str | None = None
    escaped = False
    cut = len(text)
    for idx, ch in enumerate(text):
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch in ":=" and depth == 0:
            cut = idx
            break
    match = re.match(r"\w+", text[:cut].strip())
    return match.group(0) if match else None


def _guard_c_signature_present(
    requirement: tuple[str, tuple[str, ...] | None, str | None, str | None],
    body: str,
) -> bool:
    """Return True iff an article body satisfies a Guard C requirement (C-5)."""
    rendering, params, class_name, func_name = requirement
    normalized = _normalize_guard_c_body(body)
    if params is None or func_name is None:
        return " ".join(rendering.split()) in normalized
    if class_name is not None:
        pattern = re.compile(
            rf"(?<![\w.])(?:{re.escape(class_name)}\.)?{re.escape(func_name)}\s*\("
        )
    else:
        pattern = re.compile(rf"(?<![\w.]){re.escape(func_name)}\s*\(")
    for match in pattern.finditer(normalized):
        segment = _capture_balanced_parens(normalized, match.end() - 1)
        if segment is None:
            continue
        names: list[str] = []
        for part in _split_top_level_commas(segment):
            name = _param_name_from_part(part)
            if name is not None:
                names.append(name)
        if tuple(names) == tuple(params):
            return True
    return False


def _load_guard_c_sources(
    project_root: Path,
    rel_posix_path: str,
    article_path: str,
    current_content: str | None = None,
    wiki_root: Path | None = None,
    git_cache: GitSessionCache | None = None,
) -> tuple[Any, str | None, str] | None:
    """Load (inspector, base_content, current_content) or None for no-check paths."""
    from brain79.core.ast_guards import get_inspector_for_path

    inspector = get_inspector_for_path(rel_posix_path)
    if inspector is None:
        return None

    p_root = project_root.resolve()
    try:
        target_disk = _resolve_contained_path(p_root, rel_posix_path)
    except ValueError as exc:
        raise ValidationError(
            rule="path_outside_project_root",
            path=article_path,
            message=str(exc),
            actionable="Remove symlinks or path traversals pointing outside the project root from applies_to.",
        ) from exc

    if current_content is None:
        if not target_disk.is_file():
            return None
        try:
            current_content = target_disk.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ValidationError(
                rule="ast_verification_failed",
                path=article_path,
                message=f"Cannot read target '{rel_posix_path}' for AST verification ({type(exc).__name__}: {exc}).",
                actionable="Ensure the governed file is readable valid UTF-8, or update the article directly.",
            ) from exc

    if len(current_content.encode("utf-8")) > MAX_AST_SOURCE_BYTES:
        return None

    w_root = (wiki_root or (p_root / ".brain-79")).resolve()
    try:
        wiki_rel = rel_posix(w_root, p_root)
    except ValueError:
        wiki_rel = ".brain-79"

    clean_art = normalize_wiki_rel_path(article_path)
    base_rev: str | None = None
    try:
        base_rev = resolve_article_baseline_commit(
            p_root, wiki_rel, clean_art, timeout=2.0, git_cache=git_cache
        )
    except NotAGitRepoError:
        return None
    except (GitTimeoutError, GitError, OSError) as exc:
        raise ValidationError(
            rule="ast_verification_failed",
            path=article_path,
            message=f"Git operational error while resolving base revision for '{rel_posix_path}': {exc}",
            actionable="Check Git repository health or update the article directly in writes/edits.",
        ) from exc

    if not base_rev:
        return None

    try:
        base_content = git_show_blob(
            p_root, base_rev, rel_posix_path, timeout=2.0, cache=git_cache
        )
    except NotAGitRepoError:
        return None
    except (GitTimeoutError, GitError, OSError) as exc:
        raise ValidationError(
            rule="ast_verification_failed",
            path=article_path,
            message=f"Git operational error while loading base blob '{base_rev}:{rel_posix_path}': {exc}",
            actionable="Check Git repository health or update the article directly in writes/edits.",
        ) from exc

    if base_content is not None and len(base_content.encode("utf-8")) > MAX_AST_SOURCE_BYTES:
        return None
    return inspector, base_content, current_content


def has_public_api_changes(
    project_root: Path,
    rel_posix_path: str,
    article_path: str,
    current_content: str | None = None,
    wiki_root: Path | None = None,
    git_cache: GitSessionCache | None = None,
) -> tuple[bool, str]:
    """Verify whether any public symbol signature changed in a governed source file.

    Dispatches to the registered LanguageInspector for ``rel_posix_path``'s
    extension, enforcing path containment, 2 MB source-size bounds, and
    fail-closed Git/parser error handling.
    """
    loaded = _load_guard_c_sources(
        project_root, rel_posix_path, article_path,
        current_content=current_content, wiki_root=wiki_root, git_cache=git_cache,
    )
    if loaded is None:
        return False, ""
    inspector, base_content, current_content = loaded

    try:
        if base_content is None:
            curr_sigs = inspector.extract_signatures(current_content)
            if curr_sigs:
                first_sym = sorted(curr_sigs.keys())[0]
                return True, f"new public symbol '{first_sym}' in {rel_posix_path}"
            return False, ""

        diff = inspector.compare_sources(base_content, current_content, rel_posix_path)
        return diff.has_changes, diff.description
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            rule="ast_verification_failed",
            path=article_path,
            message=f"AST inspector '{type(inspector).__name__}' failed for '{rel_posix_path}' ({type(exc).__name__}: {exc}).",
            actionable="Check the source file syntax or update the article directly in writes/edits.",
        ) from exc


def _guard_c_requirements(
    project_root: Path,
    rel_posix_path: str,
    article_path: str,
    current_content: str | None = None,
    wiki_root: Path | None = None,
    git_cache: GitSessionCache | None = None,
) -> tuple[list[tuple[str, tuple[str, ...] | None, str | None, str | None]], list[str]]:
    """Compute sorted required and removed Guard C renderings (C-4, C-8).

    Inspector-less paths and unresolvable baselines yield no requirement.
    """
    loaded = _load_guard_c_sources(
        project_root, rel_posix_path, article_path,
        current_content=current_content, wiki_root=wiki_root, git_cache=git_cache,
    )
    if loaded is None:
        return [], []
    inspector, base_content, current_content = loaded
    try:
        curr_sigs = inspector.extract_signatures(current_content)
        base_sigs = inspector.extract_signatures(base_content) if base_content is not None else {}
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(
            rule="ast_verification_failed",
            path=article_path,
            message=f"AST inspector '{type(inspector).__name__}' failed for '{rel_posix_path}' ({type(exc).__name__}: {exc}).",
            actionable="Check the source file syntax or update the article directly in writes/edits.",
        ) from exc

    if getattr(inspector, "language", None) == "python":
        from brain79.core.ast_guards.python_inspector import _python_required_and_removed_renderings

        return _python_required_and_removed_renderings(base_sigs, curr_sigs)

    required: list[tuple[str, tuple[str, ...] | None, str | None, str | None]] = []
    removed: list[str] = []
    for key in sorted(curr_sigs):
        if key not in base_sigs or base_sigs.get(key) != curr_sigs.get(key):
            rendering = " ".join(str(curr_sigs[key]).split())
            if rendering:
                required.append((rendering, None, None, None))
    for key in sorted(base_sigs):
        if key not in curr_sigs:
            rendering = " ".join(str(base_sigs[key]).split())
            if rendering:
                removed.append(rendering)
    required.sort(key=lambda entry: entry[0])
    return required, sorted(set(removed))
