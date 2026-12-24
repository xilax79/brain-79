"""Python AST public API signature inspector (Guard C)."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from brain79.core.ast_guards.base import SignatureDiff
from brain79.core.frontmatter import ValidationError
from brain79.core.git_ops import (
    GitError,
    GitSessionCache,
    GitTimeoutError,
    NotAGitRepoError,
    git_last_commit_for_path,
    git_rev_parse_head,
    git_show_blob,
)
from brain79.core.locks import normalize_wiki_rel_path, rel_posix


def _extract_function_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[Any, ...]:
    args = node.args
    pos_args = [a.arg for a in args.args]
    posonly_args = [a.arg for a in getattr(args, "posonlyargs", [])]
    kwonly_args = [a.arg for a in args.kwonlyargs]
    vararg = args.vararg.arg if args.vararg else None
    kwarg = args.kwarg.arg if args.kwarg else None
    defaults = [ast.unparse(d) for d in args.defaults]
    kw_defaults = [ast.unparse(d) if d else None for d in args.kw_defaults]
    returns = ast.unparse(node.returns) if node.returns else None
    decorators = [ast.unparse(dec) for dec in getattr(node, "decorator_list", [])]
    return (posonly_args, pos_args, kwonly_args, vararg, kwarg, defaults, kw_defaults, returns, decorators)


def extract_public_python_signatures(source_code: str) -> dict[str, Any]:
    """Parse Python source and extract public signatures for top-level functions and classes."""
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        return {}

    signatures: dict[str, Any] = {}

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("_"):
                signatures[f"def {node.name}"] = _extract_function_signature(node)
        elif isinstance(node, ast.ClassDef):
            if not node.name.startswith("_"):
                methods: dict[str, Any] = {}
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        if item.name == "__init__" or not item.name.startswith("_"):
                            methods[item.name] = _extract_function_signature(item)
                    elif isinstance(item, ast.AnnAssign):
                        if isinstance(item.target, ast.Name) and not item.target.id.startswith("_"):
                            ann_value = ast.unparse(item.annotation)
                            if item.value is not None:
                                ann_value = f"{ann_value}={ast.unparse(item.value)}"
                            methods[f"var {item.target.id}"] = ann_value
                    elif isinstance(item, ast.Assign):
                        if (
                            len(item.targets) == 1
                            and isinstance(item.targets[0], ast.Name)
                            and not item.targets[0].id.startswith("_")
                        ):
                            methods[f"var {item.targets[0].id}"] = ast.unparse(item.value)
                signatures[f"class {node.name}"] = methods

    return signatures


def _render_python_callable(prefix: str, sig: tuple[Any, ...]) -> tuple[str, tuple[str, ...]]:
    """Render a Python callable signature (C-1/C-2) and its ordered param names."""
    posonly: list[str] = list(sig[0])
    positional: list[str] = list(sig[1])
    kwonly: list[str] = list(sig[2])
    vararg: str | None = sig[3]
    kwarg: str | None = sig[4]
    returns: str | None = sig[7]
    params: list[str] = [*posonly, *positional]
    names: list[str] = [*posonly, *positional]
    if vararg:
        params.append(f"*{vararg}")
        names.append(vararg)
    elif kwonly:
        params.append("*")
    params.extend(kwonly)
    names.extend(kwonly)
    if kwarg:
        params.append(f"**{kwarg}")
        names.append(kwarg)
    rendering = f"{prefix}({', '.join(params)})"
    if returns:
        rendering += f" -> {returns}"
    return rendering, tuple(names)


def _python_required_and_removed_renderings(
    base_sigs: dict[str, Any], curr_sigs: dict[str, Any]
) -> tuple[list[tuple[str, tuple[str, ...] | None, str | None, str | None]], list[str]]:
    """Compute sorted required/removed Python renderings (C-1..C-5).

    Each required entry is ``(rendering, param_names, class_name, func_name)``;
    ``param_names`` is None for ``class <Class>`` and ``<Class>.var <name>``
    renderings, whose presence predicate is substring containment.
    """
    required: list[tuple[str, tuple[str, ...] | None, str | None, str | None]] = []
    removed: list[str] = []

    for key in sorted(curr_sigs):
        curr_val = curr_sigs[key]
        if key.startswith("def "):
            name = key[4:]
            if key not in base_sigs or base_sigs.get(key) != curr_val:
                rendering, names = _render_python_callable(f"def {name}", curr_val)
                required.append((rendering, names, None, name))
        elif key.startswith("class "):
            cls_name = key[6:]
            curr_methods: dict[str, Any] = curr_val if isinstance(curr_val, dict) else {}
            base_methods: dict[str, Any] = {}
            if isinstance(base_sigs.get(key), dict):
                base_methods = base_sigs[key]
            if not curr_methods:
                if key not in base_sigs and not base_methods:
                    required.append((f"class {cls_name}", None, cls_name, None))
                continue
            for m_key in sorted(curr_methods):
                m_val = curr_methods[m_key]
                if m_key.startswith("var "):
                    var_name = m_key[4:]
                    if m_key not in base_methods or base_methods.get(m_key) != m_val:
                        required.append((f"{cls_name}.var {var_name}", None, cls_name, var_name))
                elif m_key not in base_methods or base_methods.get(m_key) != m_val:
                    rendering, names = _render_python_callable(f"{cls_name}.{m_key}", m_val)
                    required.append((rendering, names, cls_name, m_key))

    for key in sorted(base_sigs):
        base_val = base_sigs[key]
        if key.startswith("def "):
            if key not in curr_sigs:
                rendering, _names = _render_python_callable(f"def {key[4:]}", base_val)
                removed.append(rendering)
        elif key.startswith("class "):
            cls_name = key[6:]
            base_methods = base_val if isinstance(base_val, dict) else {}
            curr_methods = {}
            if isinstance(curr_sigs.get(key), dict):
                curr_methods = curr_sigs[key]
            if key not in curr_sigs and not base_methods:
                removed.append(f"class {cls_name}")
                continue
            for m_key in sorted(base_methods):
                if m_key in curr_methods:
                    continue
                if m_key.startswith("var "):
                    removed.append(f"{cls_name}.var {m_key[4:]}")
                else:
                    rendering, _names = _render_python_callable(f"{cls_name}.{m_key}", base_methods[m_key])
                    removed.append(rendering)

    required.sort(key=lambda entry: entry[0])
    removed = sorted(set(removed))
    return required, removed


class PythonInspector:
    """LanguageInspector implementation for Python (.py) source files."""

    extensions: tuple[str, ...] = (".py",)
    language: str = "python"

    def extract_signatures(self, source_code: str) -> dict[str, Any]:
        return extract_public_python_signatures(source_code)

    def compare_sources(
        self,
        base_source: str,
        current_source: str,
        rel_path: str,
    ) -> SignatureDiff:
        base_sigs = self.extract_signatures(base_source)
        curr_sigs = self.extract_signatures(current_source)

        added = set(curr_sigs.keys()) - set(base_sigs.keys())
        if added:
            return SignatureDiff(True, f"added public symbol '{sorted(added)[0]}' in {rel_path}")

        removed = set(base_sigs.keys()) - set(curr_sigs.keys())
        if removed:
            return SignatureDiff(True, f"removed public symbol '{sorted(removed)[0]}' in {rel_path}")

        for sym in sorted(curr_sigs.keys()):
            if base_sigs.get(sym) != curr_sigs[sym]:
                return SignatureDiff(True, f"changed public signature for '{sym}' in {rel_path}")

        return SignatureDiff(False, "")


def _resolve_contained_path(project_root: Path, rel_posix_path: str) -> Path:
    p_root = project_root.resolve()
    candidate = (p_root / rel_posix_path).resolve()
    if not candidate.is_relative_to(p_root):
        raise ValueError(
            f"Path '{rel_posix_path}' resolves outside project root '{p_root}' (resolved: '{candidate}')."
        )
    return candidate


def has_public_python_api_changes(
    project_root: Path,
    rel_posix_path: str,
    article_path: str,
    current_content: str | None = None,
    wiki_root: Path | None = None,
    git_cache: GitSessionCache | None = None,
) -> tuple[bool, str]:
    """AST Public API Signature Verification (Guard C).

    Checks whether any public function, class, or method signature in a .py file
    was added, removed, or changed compared to the git revision where the governing article
    was last committed (or HEAD). Supports optional GitSessionCache for HEAD/blob reuse.
    """
    if not rel_posix_path.endswith(".py"):
        return False, ""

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
            return False, ""
        try:
            current_content = target_disk.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise ValidationError(
                rule="ast_verification_failed",
                path=article_path,
                message=f"Cannot read target '{rel_posix_path}' for AST verification ({type(exc).__name__}: {exc}).",
                actionable="Ensure the governed Python file is readable valid UTF-8, or update the article directly.",
            ) from exc

    w_root = (wiki_root or (p_root / ".brain-79")).resolve()
    try:
        wiki_rel = rel_posix(w_root, p_root)
    except ValueError:
        wiki_rel = ".brain-79"

    clean_art = normalize_wiki_rel_path(article_path)
    base_rev: str | None = None

    try:
        from brain79.core.ast_guards.orchestrator import resolve_article_baseline_commit

        base_rev = resolve_article_baseline_commit(
            p_root, wiki_rel, clean_art, timeout=2.0, git_cache=git_cache
        )
    except NotAGitRepoError:
        return False, ""
    except (GitTimeoutError, GitError, OSError) as exc:
        raise ValidationError(
            rule="ast_verification_failed",
            path=article_path,
            message=f"Git operational error while resolving base revision for '{rel_posix_path}': {exc}",
            actionable="Check Git repository health or update the article directly in writes/edits.",
        ) from exc

    if not base_rev:
        return False, ""

    try:
        base_content = git_show_blob(
            p_root, base_rev, rel_posix_path, timeout=2.0, cache=git_cache
        )
    except NotAGitRepoError:
        return False, ""
    except (GitTimeoutError, GitError, OSError) as exc:
        raise ValidationError(
            rule="ast_verification_failed",
            path=article_path,
            message=f"Git operational error while loading base blob '{base_rev}:{rel_posix_path}': {exc}",
            actionable="Check Git repository health or update the article directly in writes/edits.",
        ) from exc

    inspector = PythonInspector()
    if base_content is None:
        curr_sigs = inspector.extract_signatures(current_content)
        if curr_sigs:
            first_sym = sorted(curr_sigs.keys())[0]
            return True, f"new public symbol '{first_sym}' in {rel_posix_path}"
        return False, ""

    diff = inspector.compare_sources(base_content, current_content, rel_posix_path)
    return diff.has_changes, diff.description
