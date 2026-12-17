"""
Single-call cold start orientation orchestrator and 3-signal context ranker.

Combines:
1. Routing Table (INDEX.md).
2. Active Handoff State (latest handoff summary, pending work, boot instruction, and promo warnings).
3. Governing Knowledge Articles (inlining content of top ranked articles via 3-signal context ranker).
"""

from pathlib import Path
import subprocess
from typing import Any

from brain79.config import get_project_root, get_wiki_root
from brain79.core.context import rank_context_articles
from brain79.core.frontmatter import parse_frontmatter
from brain79.core.handoff import (
    HANDOFF_ESCALATION_AGE_DAYS,
    HANDOFF_ESCALATION_COMMITS,
    _resolve_handoff_path,
    read_handoff,
)
from brain79.core.handoff_freshness import compute_handoff_freshness
from brain79.core.locks import normalize_posix_input
from brain79.core.navigation import extract_title_and_summary
from brain79.core.wiki import get_index, read_article

MAX_ORIENT_INLINE_CHARS = 64_000
_ORIENT_TAIL_BASE_RESERVE_CHARS = 2_000
_MANIFEST_ENTRY_RESERVE_CHARS = 220
_UNREAD_ACTIVE_RESERVE_CHARS = 1_000


def _parse_semver(version_str: str) -> tuple[int, int, int] | None:
    """Parse leading (major, minor, patch) from a semantic version string (including pre-release/dev suffixes)."""
    import re

    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", version_str.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _forward_skew_notice(running_version: str) -> str:
    return (
        f"> ℹ️ **Protocol update available**: Project templates predate brain79 v{running_version}. "
        "Run 'brain79 update-project' to sync AGENTS.md and SCHEMA.md."
    )


def check_protocol_version_skew(project_root: Path, wiki_root: Path) -> str | None:
    """Inspect AGENTS.md delimiter version and SCHEMA.md schema_version for protocol skew."""
    from brain79 import __version__
    from brain79.core.frontmatter import CURRENT_SCHEMA_VERSION, load_active_schema
    from brain79.core.init_project import AGENTS_START_REGEX

    notices: list[str] = []

    schema = load_active_schema(wiki_root)
    if schema.schema_version > CURRENT_SCHEMA_VERSION:
        notices.append(
            f"> ⚠️ **Forward-skew schema detected**: Repository SCHEMA.md declares "
            f"`schema_version: {schema.schema_version}`, which is newer than brain79 v{__version__} "
            f"(supports up to `schema_version: {CURRENT_SCHEMA_VERSION}`). Read-only mode is active; upgrade brain79 before mutating."
        )

    agents_file = project_root / "AGENTS.md"
    agents_notice: str | None = None
    if not agents_file.is_file():
        agents_notice = _forward_skew_notice(__version__)
    else:
        try:
            content = agents_file.read_text(encoding="utf-8")
            m_start = AGENTS_START_REGEX.search(content)
            if not m_start:
                agents_notice = _forward_skew_notice(__version__)
            else:
                version_in_block = m_start.group(1)
                if not version_in_block:
                    agents_notice = _forward_skew_notice(__version__)
                else:
                    running_ver = _parse_semver(__version__)
                    block_ver = _parse_semver(version_in_block)
                    if running_ver is not None and block_ver is not None:
                        if running_ver < block_ver:
                            agents_notice = (
                                f"> ⚠️ **Stale brain79 server/CLI detected**: Running brain79 v{__version__} is older than "
                                f"project protocol templates (v{version_in_block}). "
                                "Restart your MCP client/server or run 'brain79 update' to upgrade."
                            )
                        elif running_ver > block_ver:
                            agents_notice = _forward_skew_notice(__version__)
                    elif version_in_block != __version__:
                        agents_notice = _forward_skew_notice(__version__)
        except Exception:
            agents_notice = _forward_skew_notice(__version__)

    schema_file = wiki_root / "SCHEMA.md"
    if not schema_file.is_file():
        if agents_notice is None:
            agents_notice = _forward_skew_notice(__version__)
    elif schema.schema_version < CURRENT_SCHEMA_VERSION:
        notices.append(
            f"> ⚠️ **Schema upgrade available**: `.brain-79/SCHEMA.md` is at `schema_version: {schema.schema_version}` "
            f"(current: `{CURRENT_SCHEMA_VERSION}`). Run `brain79 migrate --apply` or `brain79 update-project` to upgrade."
        )

    if agents_notice:
        notices.append(agents_notice)

    return "\n\n".join(notices) if notices else None


def orient(
    task: str | None = None,
    paths: list[str] | None = None,
    max_articles: int = 4,
    wiki_root: Path | None = None,
    *,
    workspace_index: Any = None,
    git_cache: Any = None,
    agent_id: str | None = None,
    worktree_id: str | None = None,
    session_id: str | None = None,
) -> str:
    """
    Execute 1-call cold start orientation.

    Args:
        task: Optional high-level goal or task description.
        paths: Optional list of workspace file paths the agent intends to touch.
        max_articles: Maximum number of governing articles to inline (default: 4).
        wiki_root: Optional custom wiki root path.
        workspace_index: Optional pre-built WorkspaceIndex to reuse.
        git_cache: Optional pre-built GitSessionCache to reuse.

    Returns:
        Structured markdown combining navigation, handoff state, and governing articles.
    """
    w_root = (wiki_root or get_wiki_root()).resolve()
    if workspace_index is not None:
        p_root = workspace_index.project_root
    else:
        p_root = (w_root.parent if w_root.parent.exists() else get_project_root()).resolve()

    sections: list[str] = [
        "# Brain-79 — Session Cold Start Orientation",
        "",
    ]

    skew_notice = check_protocol_version_skew(p_root, w_root)
    if skew_notice:
        sections.append(skew_notice)
        sections.append("")

    sections.append("## 🗺️ Project Index (Routing Table)")

    # 1. INDEX.md / Routing Table
    try:
        index_content = get_index(wiki_root=w_root)
        sections.append(index_content.strip())
    except Exception as exc:
        sections.append(f"*Could not read INDEX.md: {exc}*")

    # 2. Active Schema Summary
    sections.extend(["", "---", "", "## 📐 Active Schema Summary"])
    from brain79.core.frontmatter import SchemaConfigError, load_active_schema

    try:
        active_schema = load_active_schema(w_root)
        sections.append(f"- **Profile:** `{active_schema.profile}`")
        sections.append(f"- **Enforcement:** `{active_schema.enforcement}`")
        sections.append("- **Managed Directories:**")
        for loc, tname in sorted(active_schema.location_to_type.items()):
            tcfg = active_schema.types.get(tname, {})
            req_fields = ", ".join(f"`{f}`" for f in tcfg.get("required", []))
            extra_note = ""
            if active_schema.profile == "software" and loc in ("architecture", "features"):
                if active_schema.enforcement == "strict":
                    extra_note = "; `applies_to` is strict-required"
                else:
                    extra_note = "; `applies_to` is recommended"
            sections.append(f"  - `{loc}/` → type: `{tname}` (required: {req_fields}{extra_note})")
    except SchemaConfigError:
        raise
    except Exception as exc:
        sections.append(f"*Could not load active schema: {exc}*")

    sections.extend(["", "---", ""])

    # Advisory prompt if architectural decision deficit exists
    try:
        from brain79.core.lint_organizational import check_architectural_decision_deficit

        adr_issues = check_architectural_decision_deficit(w_root)
        if adr_issues:
            sections.extend([
                f"> 💡 **Advisory**: {adr_issues[0].message} {adr_issues[0].actionable}",
                "",
            ])
    except Exception:
        pass

    # Foundational anchor banners (R-3.1): reuse the wiki snapshot paths so
    # no second filesystem walk is added; SchemaConfigError propagates.
    try:
        if (w_root / "SCHEMA.md").is_file():
            from brain79.core.context import get_wiki_snapshot as _get_snapshot_banners
            from brain79.core.frontmatter import load_active_schema as _load_schema_banners
            from brain79.core.lint_organizational import check_missing_foundational_articles

            banner_schema = _load_schema_banners(w_root)
            if banner_schema.profile == "software":
                banner_issues = check_missing_foundational_articles(
                    w_root, md_files=_get_snapshot_banners(wiki_root=w_root)
                )
                for banner_issue in banner_issues:
                    sections.extend([
                        f"> ⚠️ **Missing foundational article (`{banner_issue.path}/`)**: {banner_issue.message} {banner_issue.actionable}",
                        "",
                    ])
    except SchemaConfigError:
        raise
    except Exception:
        pass

    # Operation-scoped WorkspaceIndex and shared GitSessionCache (built once per orient invocation)
    from brain79.core.drift import WorkspaceIndex, detect_all_drift
    from brain79.core.git_ops import GitSessionCache

    if git_cache is None:
        git_cache = getattr(workspace_index, "git_cache", None) or GitSessionCache()
    ws = workspace_index if workspace_index is not None else WorkspaceIndex.build(p_root, w_root, git_cache=git_cache)

    # 3. Latest Handoff
    try:
        target_handoff = _resolve_handoff_path(
            "latest",
            wiki_root=w_root,
            agent_id=agent_id,
            worktree_id=worktree_id,
        )
        freshness = compute_handoff_freshness(
            target_handoff,
            wiki_root=w_root,
            workspace_index=ws,
            git_cache=git_cache,
        )
        handoff_content, has_promotion_pending = read_handoff(
            "latest",
            wiki_root=w_root,
            for_orient=True,
            freshness=freshness,
            agent_id=agent_id,
            worktree_id=worktree_id,
        )
        if has_promotion_pending:
            sections.append(
                "> ⚠️ **Knowledge pending promotion**: the prior session noted critical insights "
                "pending distillation into the permanent wiki. Review and promote when appropriate.\n"
            )
        sections.append(handoff_content.strip())

        # Escalation of aging pending work
        raw_handoff_text = target_handoff.read_text(encoding="utf-8")
        has_pending_work = (
            "## Pending work" in raw_handoff_text
            or "## Trabajo pendiente" in raw_handoff_text
        )
        age_exceeded = freshness.age_seconds >= 86400 * HANDOFF_ESCALATION_AGE_DAYS
        commits_exceeded = (
            freshness.commits_since is not None
            and freshness.commits_since >= HANDOFF_ESCALATION_COMMITS
        )
        if has_pending_work and (age_exceeded or (commits_exceeded and freshness.state != "fresh")):
            sections.append(
                "\n> ⚠️ **Pending work in this handoff is aging**: promote long-lived items "
                "to the roadmap or backlog (architecture/ or topics/), or run `brain79 handoff-purge`."
            )
    except FileNotFoundError:
        sections.extend([
            "## ⏱️ Active handoff state",
            "No prior handoff found (`handoffs/` is empty). Ready for first session.",
        ])
    except Exception as exc:
        sections.extend([
            "## ⏱️ Active handoff state",
            f"*Could not load latest handoff: {exc}*",
        ])

    # 3. Governing Knowledge Articles (3-Signal Ranker)
    if workspace_index is not None:
        p_root = workspace_index.project_root
    else:
        p_root = (w_root.parent if w_root.parent.exists() else get_project_root()).resolve()

    # Surface a degraded WorkspaceIndex build (spec R-4.5).
    if getattr(ws, "git_ls_files_degraded", False):
        sections.append(
            f"Warning: {ws.degraded_reason}; workspace scan used filesystem fallback."
        )

    # Unconditional Git working-tree path discovery (even when task=None, paths=None)
    discovered_paths: list[str] = []
    try:
        from brain79.core.git_ops import GitError, GitTimeoutError, git_dirty_paths

        from brain79.core.validation import resolve_wiki_rel_posix

        discovered_paths = git_dirty_paths(p_root, exclude_prefix=f"{resolve_wiki_rel_posix(w_root, p_root)}/", timeout=2.0)[:50]
    except GitTimeoutError:
        discovered_paths = []
        sections.append(
            "Warning: git dirty-path discovery timed out after 2.0s; path signals may be incomplete."
        )
    except (GitError, OSError):
        discovered_paths = []

    effective_paths: list[str] = []
    if paths:
        for p in paths:
            clean_p = normalize_posix_input(p).lstrip("/")
            if clean_p and clean_p not in effective_paths:
                effective_paths.append(clean_p)
    for dp in discovered_paths:
        if dp not in effective_paths:
            effective_paths.append(dp)

    # Unconditional drift detection across entire wiki
    all_drifts = detect_all_drift(
        wiki_root=w_root,
        project_root=p_root,
        workspace_index=ws,
        git_cache=git_cache,
    )

    seen_drifts: set[tuple[str, str, str]] = set()
    drift_alerts: list[str] = []
    for d in all_drifts:
        art_path = d.get("article_path", "")
        ws_file = d.get("workspace_file", d.get("target_file", ""))
        kind = d.get("drift_kind", "modified").upper()
        key = (art_path, ws_file, kind)
        if key not in seen_drifts:
            seen_drifts.add(key)
            tag = "[TRANSITIVE]" if kind == "TRANSITIVE" else "[DIRECT]"
            msg = d.get("message", f"governed file {ws_file} modified")
            drift_alerts.append(
                f"> ⚠️ **Documentation Drift Suspected** ({tag}): Article '{art_path}' governs '{ws_file}' "
                f"({msg}). Verify accuracy before proceeding."
            )

    if drift_alerts:
        sections.extend([
            "",
            "---",
            "",
            "## ⚠️ Documentation Drift Alerts",
            *drift_alerts,
            "",
            "> **Action**: Update drifted articles via `brain79_edit` or `brain79_session_commit`, or pass eligible "
            "internal leaf code refactors in `verified_articles=[{\"path\": \"...\", \"reason\": \"...\"}]` "
            "during `brain79_session_commit`.",
        ])

    # Foundational product anchor (R-3.3): resolve the primary anchor and
    # prepare its bounded section / pointer line before governing articles.
    anchor_rel: str | None = None
    anchor_raw: str | None = None
    anchor_section: str | None = None
    anchor_pointer_line: str | None = None
    anchor_eligible = False
    if (w_root / "SCHEMA.md").is_file():
        from brain79.core.frontmatter import ValidationError, load_active_schema as _load_schema_anchor
        from brain79.core.validation import MAX_ARTICLE_BYTES, select_primary_product_anchor

        try:
            anchor_schema = _load_schema_anchor(w_root)
        except SchemaConfigError:
            raise
        if anchor_schema.profile == "software":
            anchor_rel = select_primary_product_anchor(w_root, anchor_schema)
            if anchor_rel is not None:
                try:
                    anchor_raw = read_article(anchor_rel, wiki_root=w_root).strip()
                except SchemaConfigError:
                    raise
                except (OSError, UnicodeDecodeError, ValueError, ValidationError):
                    anchor_raw = None
                    anchor_rel = None
            if anchor_rel is not None and anchor_raw is not None:
                try:
                    _anchor_meta, _anchor_body = parse_frontmatter(anchor_raw)
                    anchor_summary = str(_anchor_meta.get("summary") or "").strip()
                except Exception:
                    anchor_summary = ""
                if not anchor_summary:
                    _, anchor_summary = extract_title_and_summary(anchor_raw)
                anchor_pointer_line = f"> 🧭 **Foundational product anchor**: `{anchor_rel}` — {anchor_summary}"
                anchor_eligible = len(anchor_raw.encode("utf-8")) <= MAX_ARTICLE_BYTES
                if anchor_eligible:
                    anchor_section = f"## 🧭 Foundational Product Anchor\n\n### Product anchor: {anchor_rel}\n\n{anchor_raw}"

    # Case A — unscoped cold start on a clean working tree (R-3.3.2): the
    # anchor precedes the governing-articles block (which stays unentered).
    if not task and not effective_paths:
        if anchor_pointer_line is not None:
            current_chars_a = sum(len(s) + 1 for s in sections)
            if anchor_section is not None and current_chars_a + len(anchor_section) <= MAX_ORIENT_INLINE_CHARS:
                sections.extend(["", "---", "", anchor_section])
            elif current_chars_a + len(anchor_pointer_line) + 2 <= MAX_ORIENT_INLINE_CHARS:
                sections.extend(["", anchor_pointer_line])

    if task or effective_paths:
        sections.extend(["", "---", "", "## 📖 Governing Knowledge Articles"])
        effective_max = max(1, max_articles) if max_articles > 0 else 4
        ranked = rank_context_articles(
            task=task,
            paths=effective_paths if effective_paths else None,
            top_n=effective_max,
            wiki_root=w_root,
        )

        surfaced_rels: set[str] = set()
        manifest_articles: list[tuple[str, str, str, str]] = []
        if not ranked:
            sections.append("No specific governing articles matched the task or paths.")
        else:
            inlined_count = 0
            current_chars = sum(len(s) + 1 for s in sections)

            for idx, (score, article_p, reasons) in enumerate(ranked):
                try:
                    from brain79.core.navigation import is_index_path

                    rel_p = article_p.relative_to(w_root).as_posix()
                    if is_index_path(rel_p) or rel_p == "SCHEMA.md":
                        continue
                    content = read_article(rel_p, wiki_root=w_root)
                    reasons_str = ", ".join(reasons)
                    article_header = f"### === Article: {rel_p} ===\n*Relevance Score: {score:.1f} | Match Signals: {reasons_str}*\n\n"
                    article_block = article_header + content.strip() + "\n\n"
                    remaining_after = len(ranked) - idx - 1
                    tail_reserve = (
                        _ORIENT_TAIL_BASE_RESERVE_CHARS
                        + remaining_after * _MANIFEST_ENTRY_RESERVE_CHARS
                        if remaining_after > 0
                        else (_UNREAD_ACTIVE_RESERVE_CHARS if (task and not paths) else 0)
                    )

                    if (
                        manifest_articles
                        or (current_chars + len(article_block) > MAX_ORIENT_INLINE_CHARS)
                        or (
                            inlined_count > 0
                            and current_chars + len(article_block) + tail_reserve
                            > MAX_ORIENT_INLINE_CHARS
                        )
                    ):
                        meta, body = parse_frontmatter(content)
                        summary = str(meta.get("summary") or "").strip()
                        if not summary:
                            _, summary = extract_title_and_summary(content)
                        applies = meta.get("applies_to", [])
                        applies_list = [str(x) for x in applies] if isinstance(applies, list) else ([str(applies)] if applies else [])
                        applies_str = ", ".join(f"`{a}`" for a in applies_list) if applies_list else "*(none)*"

                        h2_headers = [
                            line.removeprefix("## ").strip()
                            for line in body.splitlines()
                            if line.strip().startswith("## ")
                        ]
                        h2_str = ", ".join(h2_headers) if h2_headers else "*(none)*"
                        manifest_articles.append((rel_p, summary, applies_str, h2_str))
                        surfaced_rels.add(rel_p)
                    else:
                        sections.append(f"### === Article: {rel_p} ===")
                        sections.append(f"*Relevance Score: {score:.1f} | Match Signals: {reasons_str}*")
                        sections.append("")
                        sections.append(content.strip())
                        sections.append("")
                        current_chars += len(article_block)
                        inlined_count += 1
                        surfaced_rels.add(rel_p)
                except Exception:
                    continue

            if inlined_count == 0 and not manifest_articles:
                sections.append("No governing articles inlined.")

            if manifest_articles:
                sections.extend([
                    "---",
                    "",
                    "## 🚨 Mandatory Reading Manifest (Must Read Before Editing)",
                    "",
                    "The governing context exceeds the 64,000-character inline budget. The following governing articles "
                    "must be read using `brain79_read_batch(paths=[...])` before modifying code or documentation:",
                    "",
                ])
                for rel_p, summary, applies_str, h2_str in manifest_articles:
                    sections.append(f"- **`{rel_p}`**: {summary}")
                    sections.append(f"  - **Governs (`applies_to`)**: {applies_str}")
                    sections.append(f"  - **Key Sections**: {h2_str}")

        # Case B (R-3.3.3): after governing articles, inline or point to the
        # anchor unless it was already surfaced as a ranked article.
        if anchor_rel is not None and anchor_raw is not None and anchor_rel not in surfaced_rels:
            current_chars_b = sum(len(s) + 1 for s in sections)
            unread_tail_reserve = _UNREAD_ACTIVE_RESERVE_CHARS if (task and not paths) else 0
            if (
                anchor_eligible
                and anchor_section is not None
                and not manifest_articles
                and current_chars_b + len(anchor_section) + unread_tail_reserve <= MAX_ORIENT_INLINE_CHARS
            ):
                sections.extend(["", "---", "", anchor_section])
                surfaced_rels.add(anchor_rel)
            elif anchor_pointer_line is not None and current_chars_b + len(anchor_pointer_line) + 2 <= MAX_ORIENT_INLINE_CHARS:
                sections.extend(["", anchor_pointer_line])

        if task and not paths:
            from brain79.core.context import get_wiki_snapshot
            from brain79.core.frontmatter import INACTIVE_STATUSES

            from brain79.core.navigation import is_index_path

            unread_active: list[str] = []
            for snap_p in get_wiki_snapshot(wiki_root=w_root):
                snap_rel = snap_p.relative_to(w_root).as_posix()
                if is_index_path(snap_rel) or snap_rel == "SCHEMA.md" or snap_rel in surfaced_rels:
                    continue
                try:
                    snap_text = snap_p.read_text(encoding="utf-8")
                    snap_meta, _ = parse_frontmatter(snap_text) if snap_text.startswith("---") else ({}, snap_text)
                    s_status = str((snap_meta or {}).get("status", "")).lower()
                    s_stability = str((snap_meta or {}).get("stability", "")).lower()
                    if s_status in INACTIVE_STATUSES or s_stability in INACTIVE_STATUSES:
                        continue
                except Exception:
                    pass
                unread_active.append(snap_rel)

            if unread_active:
                shown = unread_active[:20]
                extra = len(unread_active) - len(shown)
                paths_arg = ", ".join(f'"{p}"' for p in shown)
                suffix = f" (+{extra} more in INDEX.md)" if extra > 0 else ""
                sections.extend([
                    "",
                    f"> **Unread active articles ({len(unread_active)} remaining)**: fetch via "
                    f"`brain79_read_batch(paths=[{paths_arg}])`{suffix}.",
                ])

    return "\n".join(sections)


orient_session = orient

