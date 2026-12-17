"""Handoff freshness, provenance, and authority decay evaluation.

Provides deterministic digest calculation, git provenance extraction,
and freshness classification to prevent stale handoffs from masquerading
as active instructions.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import os
from pathlib import Path
import stat
import re
import subprocess
from typing import Any

from brain79.core.frontmatter import parse_frontmatter


@dataclass(frozen=True)
class HandoffFreshness:
    """Evaluation result for a handoff's freshness and authority."""

    state: str  # "fresh" | "stale" | "unverified" | "foreign_branch"
    reasons: list[str]
    age_seconds: float
    commits_since: int | None
    handoff_branch: str
    current_branch: str
    changed_wiki_articles: list[str]
    code_changed: bool | None


_EXCLUDED_WIKI_SUBDIRS = ("handoffs", "_raw", ".locks", ".cache")
_EXCLUDED_WIKI_FILES = ("INDEX.md", ".navigation_registry.json", ".drift_manifest.json", "drift.lock")


def _run_git(args: list[str], cwd: Path, timeout: float = 3.0) -> str:
    """Execute a git command with strict timeout and clean failure handling."""
    from brain79.core.git_ops import GitError, run_git

    res = run_git(args, cwd=cwd, timeout=timeout, check_repo=False)
    if res.returncode != 0:
        raise GitError(res.stderr.strip() or f"git {' '.join(args)} failed (rc={res.returncode})")
    return res.stdout.strip()


def _resolve_git_dir(project_root: Path) -> Path | None:
    """Resolve the real .git directory, supporting both regular repositories and Git worktrees."""
    git_entry = project_root / ".git"
    if git_entry.is_dir():
        return git_entry
    if git_entry.is_file():
        try:
            line = git_entry.read_text(encoding="utf-8").strip()
            if line.startswith("gitdir:"):
                raw_target = line[len("gitdir:"):].strip()
                resolved = (project_root / raw_target).resolve()
                if resolved.is_dir():
                    return resolved
        except Exception:
            return None
    return None


def is_git_workspace(project_root: Path, git_cache: Any = None) -> bool:
    """Check if project root is inside a git working directory."""
    resolved = project_root.resolve()
    if git_cache is not None and resolved in git_cache.is_git_repo_by_root:
        return bool(git_cache.is_git_repo_by_root[resolved])
    result = False
    git_path = project_root / ".git"
    has_valid_dot_git = (git_path.is_dir() and (git_path / "HEAD").is_file()) or (
        git_path.is_file()
        and git_path.read_text(encoding="utf-8", errors="ignore").lstrip().startswith("gitdir:")
    )
    if has_valid_dot_git:
        result = True
    else:
        try:
            toplevel = _run_git(["rev-parse", "--show-toplevel"], cwd=project_root)
            if toplevel:
                top_path = Path(toplevel).resolve()
                if top_path == resolved:
                    result = True
                else:
                    try:
                        rel_parts = resolved.relative_to(top_path).parts
                        if not any(part.startswith(".pytest") or part.startswith("pytest") for part in rel_parts):
                            result = True
                    except ValueError:
                        result = False
        except Exception:
            result = False
    if git_cache is not None:
        git_cache.is_git_repo_by_root[resolved] = result
    return result


def get_git_branch(project_root: Path) -> str:
    """Return the current git branch name, 'detached', or 'none'/'unknown'."""
    if not is_git_workspace(project_root):
        return "none"
    try:
        git_dir = _resolve_git_dir(project_root)
        if git_dir is not None:
            head_file = git_dir / "HEAD"
            if head_file.is_file():
                text = head_file.read_text(encoding="utf-8").strip()
                if text.startswith("ref: refs/heads/"):
                    return text[len("ref: refs/heads/"):]
                if re.fullmatch(r"[0-9a-fA-F]{40}", text):
                    return "detached"
        branch = _run_git(["symbolic-ref", "--short", "HEAD"], cwd=project_root)
        return branch if branch else "detached"
    except subprocess.CalledProcessError:
        return "detached"
    except Exception:
        return "unknown"


def get_git_head(project_root: Path) -> str:
    """Return the current git commit SHA or 'none'/'unknown'."""
    if not is_git_workspace(project_root):
        return "none"
    try:
        git_dir = _resolve_git_dir(project_root)
        if git_dir is not None:
            head_file = git_dir / "HEAD"
            if head_file.is_file():
                text = head_file.read_text(encoding="utf-8").strip()
                if re.fullmatch(r"[0-9a-fA-F]{40}", text):
                    return text
                if text.startswith("ref: "):
                    ref_path = git_dir / text[len("ref: "):]
                    if ref_path.is_file():
                        ref_text = ref_path.read_text(encoding="utf-8").strip()
                        if re.fullmatch(r"[0-9a-fA-F]{40}", ref_text):
                            return ref_text
        return _run_git(["rev-parse", "HEAD"], cwd=project_root)
    except Exception:
        return "unknown"


def compute_wiki_digest(wiki_root: Path) -> str:
    """Compute sha256 over sorted (posix_rel_path, sha256(bytes)) pairs of permanent wiki articles.

    Excludes handoffs/, _raw/, .locks/, INDEX.md, and .navigation_registry.json.
    Independent of filesystem mtime.
    """
    if not wiki_root.exists():
        return hashlib.sha256(b"").hexdigest()

    from brain79.core.navigation import is_index_path

    entries: list[tuple[str, str]] = []
    for p in wiki_root.rglob("*.md"):
        if not p.is_file():
            continue
        rel = p.relative_to(wiki_root).as_posix()
        parts = rel.split("/")
        if parts[0] in _EXCLUDED_WIKI_SUBDIRS or rel in _EXCLUDED_WIKI_FILES or is_index_path(rel):
            continue
        try:
            content_hash = hashlib.sha256(p.read_bytes()).hexdigest()
            entries.append((rel, content_hash))
        except OSError:
            continue

    entries.sort(key=lambda x: x[0])
    hasher = hashlib.sha256()
    for rel, chash in entries:
        hasher.update(f"{rel}:{chash}\n".encode("utf-8"))
    return hasher.hexdigest()


def compute_code_digest(
    project_root: Path,
    workspace_files: list[str] | set[str] | None = None,
    wiki_root: Path | None = None,
) -> str:
    digest, _timed_out = _compute_code_digest_detailed(
        project_root, workspace_files=workspace_files, wiki_root=wiki_root
    )
    return digest


def _compute_code_digest_detailed(
    project_root: Path,
    workspace_files: list[str] | set[str] | None = None,
    wiki_root: Path | None = None,
    stage0_oid_map: dict[str, str] | None = None,
) -> tuple[str, bool]:
    """Compute sha256 over sorted (path, blob_sha) pairs outside .brain-79.

    Uses git index + untracked files to be commit-independent (commit of same tree yields same hash).
    Tolerates deleted files in working tree, submodules, and symlinks.
    In software profile without git, falls back to WorkspaceIndex and 64 KB leaf byte-streaming.
    Returns 'none' outside git for non-software profiles, 'unknown' on error.
    """
    if not (project_root / ".git").exists() and not is_git_workspace(project_root):
        w_root = wiki_root or (project_root / ".brain-79")
        try:
            from brain79.core.frontmatter import SchemaConfigError, load_active_schema

            schema = load_active_schema(w_root)
            is_software = schema.profile == "software"
        except SchemaConfigError:
            raise
        except Exception:
            is_software = False

        if not is_software:
            return "none", False

        # Software profile fallback: walk files via WorkspaceIndex and stream 64 KB hash
        try:
            from brain79.core.drift import WorkspaceIndex, compute_file_content_digest

            raw_list = (
                workspace_files
                if workspace_files is not None
                else WorkspaceIndex.build(project_root, w_root).all_paths
            )
            try:
                wiki_rel = w_root.resolve().relative_to(project_root.resolve()).as_posix().strip("/")
            except ValueError:
                wiki_rel = ".brain-79"
            cand_files: list[str] = []
            for p in raw_list:
                norm = str(p).replace("\\", "/").strip().lstrip("/")
                if (
                    norm.startswith(".brain-79/")
                    or norm.startswith(".git/")
                    or norm == ".brain-79"
                    or norm == ".git"
                    or (wiki_rel and (norm == wiki_rel or norm.startswith(f"{wiki_rel}/")))
                ):
                    continue
                cand_files.append(norm)

            if not cand_files:
                return "none", False

            fallback_hashes: list[tuple[str, str]] = []
            for rel in sorted(cand_files):
                file_path = project_root / rel
                if file_path.is_file():
                    h = compute_file_content_digest(file_path)
                    if h is not None:
                        fallback_hashes.append((rel, h))

            if not fallback_hashes:
                return hashlib.sha256(b"empty").hexdigest(), False

            hasher = hashlib.sha256()
            for f, h in fallback_hashes:
                hasher.update(f"{f}:{h}\n".encode("utf-8"))
            return hasher.hexdigest(), False
        except Exception:
            return "unknown", False

    try:
        from brain79.core.git_ops import GitError, GitTimeoutError

        enum_oid_map: dict[str, str] | None = None
        if workspace_files is not None:
            raw_files = [str(f).strip().strip('"').strip("'") for f in workspace_files if str(f).strip()]
        else:
            # Single ls-files invocation feeds both the candidate list and
            # the stage-0 OID map (Q-4: one -s call + at most one status).
            out = _run_git(
                ["-c", "core.quotepath=false", "ls-files", "-s", "-z", "--cached", "--others", "--exclude-standard"],
                cwd=project_root,
                timeout=10.0,
            )
            raw_files = []
            enum_oid_map = {}
            for entry in out.split("\x00"):
                if not entry:
                    continue
                meta, sep, path = entry.partition("\t")
                if sep:
                    parts = meta.split()
                    if len(parts) == 3 and path:
                        raw_files.append(path)
                        if parts[2] == "0":
                            enum_oid_map[path.replace("\\", "/")] = parts[1]
                    continue
                plain = entry.strip()
                if plain:
                    raw_files.append(plain)
        files: list[str] = []
        for f in raw_files:
            norm = f.replace("\\", "/")
            if norm.startswith(".brain-79/") or norm.startswith(".git/") or norm == ".brain-79" or norm == ".git":
                continue
            files.append(norm)

        if not files:
            return hashlib.sha256(b"empty").hexdigest(), False

        existing_files: list[str] = []
        deleted_files: list[str] = []
        special_tokens: list[tuple[str, str]] = []

        for f in sorted(set(files)):
            f_path = project_root / f
            # Single lstat classification: link first (broken links included),
            # then missing, directory (submodule), regular file; any other
            # kind falls through unclassified exactly as the chained
            # is_symlink/exists/is_dir/is_file probes did.
            try:
                mode = f_path.lstat().st_mode
            except OSError:
                deleted_files.append(f)
                continue
            if stat.S_ISLNK(mode):
                try:
                    target = str(os.readlink(f_path))
                    special_tokens.append((f, f"symlink:{target}"))
                except OSError:
                    special_tokens.append((f, "symlink:broken"))
            elif stat.S_ISDIR(mode):
                # Git submodule
                try:
                    sub_head = _run_git(["rev-parse", "HEAD"], cwd=f_path)
                    special_tokens.append((f, f"submodule:{sub_head}"))
                except Exception:
                    special_tokens.append((f, "submodule:unknown"))
            elif stat.S_ISREG(mode):
                existing_files.append(f)

        # Incremental sourcing (spec R-4.1): clean stage-0 regular files take
        # their index OID token (identical to the git hash-object result for
        # the same bytes); dirty/untracked/unmapped files are hashed per-path.
        from brain79.core.git_ops import git_dirty_paths, git_ls_files_stage0

        if stage0_oid_map is not None:
            oid_map = stage0_oid_map
        elif enum_oid_map is not None:
            oid_map = enum_oid_map
        else:
            oid_map = git_ls_files_stage0(project_root, timeout=10.0)
        try:
            dirty_paths = set(git_dirty_paths(project_root, exclude_prefix=None, timeout=10.0))
        except GitTimeoutError:
            raise
        except (GitError, OSError):
            oid_map = {}
            dirty_paths = set()

        file_hashes: list[tuple[str, str]] = []
        needs_hash: list[str] = []
        for f in existing_files:
            oid = oid_map.get(f)
            if oid is not None and f not in dirty_paths:
                file_hashes.append((f, oid))
            else:
                needs_hash.append(f)
        if needs_hash:
            from brain79.core.git_ops import git_hash_object_stdin_paths

            hashes = git_hash_object_stdin_paths(project_root, needs_hash, timeout=3.0)
            if len(hashes) != len(needs_hash):
                return "unknown", False
            for f, h in zip(needs_hash, hashes):
                file_hashes.append((f, h))

        for d in deleted_files:
            special_tokens.append((d, "deleted"))

        all_entries = sorted(file_hashes + special_tokens, key=lambda x: x[0])
        hasher = hashlib.sha256()
        for f, h in all_entries:
            hasher.update(f"{f}:{h}\n".encode("utf-8"))
        return hasher.hexdigest(), False
    except GitTimeoutError:
        return "unknown", True
    except Exception:
        return "unknown", False


def _parse_created_at(raw_str: str, file_path: Path) -> datetime:
    """Parse created_at ISO 8601 timestamp or fallback to filename timestamp."""
    if raw_str:
        cleaned = raw_str.strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(cleaned)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return dt
        except ValueError:
            pass

    # Fallback to filename: handoff-YYYY-MM-DD-HHMMSS-mmm.md
    stem = file_path.stem
    if stem.startswith("handoff-"):
        parts = stem.split("-")
        if len(parts) >= 5:
            date_str = f"{parts[1]}-{parts[2]}-{parts[3]}"
            time_str = parts[4]
            if len(time_str) >= 6:
                try:
                    hour = int(time_str[0:2])
                    minute = int(time_str[2:4])
                    second = int(time_str[4:6])
                    dt = datetime.strptime(f"{date_str} {hour:02d}:{minute:02d}:{second:02d}", "%Y-%m-%d %H:%M:%S")
                    return dt.replace(tzinfo=UTC)
                except ValueError:
                    pass

    return datetime.fromtimestamp(file_path.stat().st_mtime, tz=UTC)


def _infer_wiki_root_from_handoff(handoff_path: Path) -> Path:
    """Walk ancestor directories to locate 'handoffs' and return its parent wiki root."""
    resolved = handoff_path.resolve()
    for ancestor in resolved.parents:
        if ancestor.name == "handoffs" and ancestor.parent != ancestor:
            return ancestor.parent
    return handoff_path.parent.parent


def compute_handoff_freshness(
    handoff_path: Path,
    wiki_root: Path | None = None,
    workspace_index: Any = None,
    git_cache: Any = None,
) -> HandoffFreshness:
    """Evaluate handoff freshness and calculate authority decay indicators deterministically."""
    if wiki_root is None:
        wiki_root = _infer_wiki_root_from_handoff(handoff_path)
    project_root = wiki_root.parent

    content = handoff_path.read_text(encoding="utf-8")
    frontmatter, _ = parse_frontmatter(content)

    created_at_dt = _parse_created_at(str(frontmatter.get("created_at") or ""), handoff_path)
    now_dt = datetime.now(UTC)
    age_seconds = max(0.0, (now_dt - created_at_dt).total_seconds())

    h_branch = str(frontmatter.get("git_branch") or "").strip()
    h_head = str(frontmatter.get("git_head") or "").strip()
    h_wiki_digest = str(frontmatter.get("wiki_digest") or "").strip()
    h_code_digest = str(frontmatter.get("code_digest") or "").strip()

    cur_branch = get_git_branch(project_root)
    cur_wiki_digest = compute_wiki_digest(wiki_root)
    ws_files = getattr(workspace_index, "all_paths", None) if workspace_index is not None else None
    preset_oid_map = getattr(workspace_index, "preset_stage0_oid_map", None) if workspace_index is not None else None
    cur_code_digest, code_digest_timed_out = _compute_code_digest_detailed(
        project_root, workspace_files=ws_files, wiki_root=wiki_root, stage0_oid_map=preset_oid_map
    )

    reasons: list[str] = []
    commits_since: int | None = None
    changed_wiki_articles: list[str] = []
    code_changed: bool | None = None

    is_valid_sha = bool(re.fullmatch(r"[0-9a-fA-F]{7,64}", h_head))

    # Calculate commits_since
    if is_git_workspace(project_root) and is_valid_sha:
        try:
            count_str = _run_git(["rev-list", "--count", f"{h_head}..HEAD"], cwd=project_root)
            commits_since = int(count_str)
        except Exception:
            commits_since = None

    # Calculate changed wiki articles (informational only)
    if is_git_workspace(project_root) and is_valid_sha:
        from brain79.core.navigation import is_index_path

        try:
            diff_out = _run_git(
                ["-c", "core.quotepath=false", "diff", "--relative", "--name-only", h_head, "--", ".brain-79/"],
                cwd=project_root,
            )
            for line in diff_out.splitlines():
                line = line.strip().strip('"').replace("\\", "/")
                if line.startswith(".brain-79/"):
                    sub_rel = line[len(".brain-79/"):]
                    parts = sub_rel.split("/")
                    if parts[0] not in _EXCLUDED_WIKI_SUBDIRS and sub_rel not in _EXCLUDED_WIKI_FILES and not is_index_path(sub_rel) and sub_rel.endswith(".md"):
                        if sub_rel not in changed_wiki_articles:
                            changed_wiki_articles.append(sub_rel)
            # Check untracked files
            if ws_files is not None:
                for line in ws_files:
                    if line.startswith(".brain-79/"):
                        sub_rel = line[len(".brain-79/"):]
                        parts = sub_rel.split("/")
                        if parts[0] not in _EXCLUDED_WIKI_SUBDIRS and sub_rel not in _EXCLUDED_WIKI_FILES and not is_index_path(sub_rel) and sub_rel.endswith(".md"):
                            if sub_rel not in changed_wiki_articles:
                                changed_wiki_articles.append(sub_rel)
            else:
                untracked_out = _run_git(
                    ["-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard", ".brain-79/"],
                    cwd=project_root,
                )
                for line in untracked_out.splitlines():
                    line = line.strip().strip('"').replace("\\", "/")
                    if line.startswith(".brain-79/"):
                        sub_rel = line[len(".brain-79/"):]
                        parts = sub_rel.split("/")
                        if parts[0] not in _EXCLUDED_WIKI_SUBDIRS and sub_rel not in _EXCLUDED_WIKI_FILES and not is_index_path(sub_rel) and sub_rel.endswith(".md"):
                            if sub_rel not in changed_wiki_articles:
                                changed_wiki_articles.append(sub_rel)
        except Exception:
            pass
    else:
        # Non-git or unknown HEAD: check mtime compared to created_at_dt
        from brain79.core.navigation import is_index_path

        for p in wiki_root.rglob("*.md"):
            if not p.is_file():
                continue
            sub_rel = p.relative_to(wiki_root).as_posix()
            parts = sub_rel.split("/")
            if parts[0] in _EXCLUDED_WIKI_SUBDIRS or sub_rel in _EXCLUDED_WIKI_FILES or is_index_path(sub_rel):
                continue
            if p.stat().st_mtime > created_at_dt.timestamp() + 0.1:
                changed_wiki_articles.append(sub_rel)

    # Check code changed
    if h_code_digest and h_code_digest not in ("none", "unknown") and cur_code_digest not in ("none", "unknown"):
        code_changed = (h_code_digest != cur_code_digest)
    elif h_code_digest == "none" and cur_code_digest == "none":
        code_changed = False
    else:
        code_changed = None

    # Determine State according to Precedence
    state: str = "fresh"

    # Timeout classification (spec R-4.2): a git timeout feeding the code
    # digest is unverified, never fresh/stale, with the pinned reason.
    if code_digest_timed_out:
        return HandoffFreshness(
            state="unverified",
            reasons=["code digest unavailable: timeout"],
            age_seconds=age_seconds,
            commits_since=commits_since,
            handoff_branch=h_branch or "none",
            current_branch=cur_branch,
            changed_wiki_articles=changed_wiki_articles,
            code_changed=None,
        )

    # Precedence 1: foreign_branch
    if (
        h_branch
        and cur_branch
        and h_branch not in ("none", "unknown", "detached", "")
        and cur_branch not in ("none", "unknown", "detached", "")
        and h_branch != cur_branch
    ):
        state = "foreign_branch"
        reasons.append(f"handoff recorded on branch '{h_branch}', current branch is '{cur_branch}'")
        return HandoffFreshness(
            state=state,
            reasons=reasons,
            age_seconds=age_seconds,
            commits_since=commits_since,
            handoff_branch=h_branch,
            current_branch=cur_branch,
            changed_wiki_articles=changed_wiki_articles,
            code_changed=code_changed,
        )

    # Precedence 2: stale
    wiki_differs = bool(h_wiki_digest and cur_wiki_digest and h_wiki_digest != cur_wiki_digest)
    code_differs = bool(code_changed is True)

    if wiki_differs or code_differs:
        state = "stale"
        if wiki_differs:
            reasons.append("wiki content modified since handoff")
        if code_differs:
            reasons.append("codebase modified since handoff")
        return HandoffFreshness(
            state=state,
            reasons=reasons,
            age_seconds=age_seconds,
            commits_since=commits_since,
            handoff_branch=h_branch or "none",
            current_branch=cur_branch,
            changed_wiki_articles=changed_wiki_articles,
            code_changed=code_changed,
        )

    # Precedence 3: unverified (legacy or unknown required digests)
    handoff_was_in_git = (
        (h_code_digest and h_code_digest not in ("none", "unknown"))
        or (h_head and h_head not in ("none", "unknown") and is_valid_sha)
    )
    # cur_head is legitimately unknown in a fresh repository without commits
    git_status_unknown = (cur_code_digest == "unknown" or cur_branch == "unknown")
    if (
        not h_wiki_digest
        or cur_wiki_digest == "unknown"
        or cur_code_digest == "unknown"
        or (handoff_was_in_git and git_status_unknown)
    ):
        state = "unverified"
        if not h_wiki_digest:
            reasons.append("legacy handoff lacking content provenance digests")
        else:
            reasons.append("unable to compute workspace digest")
        return HandoffFreshness(
            state=state,
            reasons=reasons,
            age_seconds=age_seconds,
            commits_since=commits_since,
            handoff_branch=h_branch or "none",
            current_branch=cur_branch,
            changed_wiki_articles=changed_wiki_articles,
            code_changed=code_changed,
        )

    # Precedence 4: fresh
    return HandoffFreshness(
        state="fresh",
        reasons=["all content digests match exactly"],
        age_seconds=age_seconds,
        commits_since=commits_since,
        handoff_branch=h_branch or "none",
        current_branch=cur_branch,
        changed_wiki_articles=[],
        code_changed=False,
    )
