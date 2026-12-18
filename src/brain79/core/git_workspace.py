"""Git workspace detection helpers.

Relocated verbatim from the retired freshness module
(SPEC-202612 S4/C-8): doctor, drift, init, and lint use
``is_git_workspace`` as a generic git-presence check, independent of
any handoff surface.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _run_git(args: list[str], cwd: Path, timeout: float = 3.0) -> str:
    """Execute a git command with strict timeout and clean failure handling."""
    from brain79.core.git_ops import GitError, run_git

    res = run_git(args, cwd=cwd, timeout=timeout, check_repo=False)
    if res.returncode != 0:
        raise GitError(res.stderr.strip() or f"git {' '.join(args)} failed (rc={res.returncode})")
    return res.stdout.strip()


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
