from datetime import datetime, timezone
import errno
import hashlib
from importlib import resources
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from typing import Any

from brain79.core.locks import cleanup_legacy_inline_locks

WIKI_DIRS_SOFTWARE = [
    "_raw/sessions",
    "_raw/commits",
    "product",
    "architecture",
    "features",
    "decisions",
    "changelog",
    "topics",
]

# Backward compatibility alias
WIKI_DIRS = WIKI_DIRS_SOFTWARE

WIKI_DIRS_GENERAL = [
    "_raw/sessions",
    "_raw/commits",
    "context",
    "topics",
    "decisions",
    "log",
]

TEMPLATE_FILES = ["SCHEMA.md", "INDEX.md"]

DERIVED_STATE_GITIGNORE_ENTRIES: tuple[str, ...] = (
    ".locks/",
    "*.lock",
    "!drift.lock",
    "*.tmp",
    "*.tmp.*",
    ".navigation_registry.json",
    ".drift_manifest.json",
    ".bootstrap_state.json",
    ".cache/",
)


def sync_wiki_gitignore(wiki_root: Path, dry_run: bool = False) -> tuple[bool, str]:
    """Idempotently ensure .brain-79/.gitignore ignores locks, temp files, and derived JSON caches.

    Preserves any custom user lines and comments already present in .brain-79/.gitignore,
    and ensures ``!drift.lock`` appears strictly after ``*.lock``.
    """
    gi_path = wiki_root / ".gitignore"
    existing_lines: list[str] = []
    if gi_path.is_file():
        existing_lines = gi_path.read_text(encoding="utf-8").splitlines()

    stripped_lines = [ln.strip() for ln in existing_lines]
    last_star_lock = max((i for i, ln in enumerate(stripped_lines) if ln == "*.lock"), default=-1)
    last_neg_drift = max((i for i, ln in enumerate(stripped_lines) if ln == "!drift.lock"), default=-1)
    needs_neg_reorder = last_neg_drift != -1 and (last_neg_drift < last_star_lock or last_star_lock == -1)

    new_lines = [ln for ln in existing_lines if ln.strip() != "!drift.lock"] if needs_neg_reorder else list(existing_lines)
    existing_stripped = {ln.strip() for ln in new_lines if ln.strip()}
    missing = [entry for entry in DERIVED_STATE_GITIGNORE_ENTRIES if entry not in existing_stripped]

    if not missing and not needs_neg_reorder and gi_path.is_file():
        return False, ".brain-79/.gitignore is already up-to-date"

    new_lines.extend(missing)
    new_content = "\n".join(new_lines) + "\n"

    if not dry_run:
        wiki_root.mkdir(parents=True, exist_ok=True)
        gi_path.write_text(new_content, encoding="utf-8", newline="\n")

    return True, f"updated .brain-79/.gitignore (+{len(missing)} derived-state entries)"


MERGE_DRIVER_NAME = "Brain-79 deterministic INDEX.md merge driver"
MERGE_DRIVER_CMD = "brain79 navigate --merge-driver %O %A %B"
GITATTRIBUTES_LINE = "INDEX.md merge=brain79-index"

DRIFT_LOCK_MERGE_DRIVER_NAME = "Brain-79 deterministic drift.lock merge driver"
DRIFT_LOCK_MERGE_DRIVER_CMD = "brain79 merge-drift-lock %O %A %B"
DRIFT_LOCK_GITATTRIBUTES_LINE = "drift.lock merge=brain79-drift-lock"

GITATTRIBUTES_RULES: tuple[str, ...] = (
    GITATTRIBUTES_LINE,
    "*/INDEX.md merge=brain79-index",
    "*/INDEX-[0-9a-f].md merge=brain79-index",
    DRIFT_LOCK_GITATTRIBUTES_LINE,
    "_raw/** !merge",
)


def ensure_gitattributes(wiki_root: Path, *, dry_run: bool = False) -> tuple[bool, str]:
    """Idempotently ensure .brain-79/.gitattributes contains all depth-bounded merge rules."""
    ga_path = wiki_root / ".gitattributes"
    existing_lines: list[str] = []
    if ga_path.is_file():
        existing_lines = ga_path.read_text(encoding="utf-8").splitlines()
    existing_stripped = {ln.strip() for ln in existing_lines}
    missing_ga = [line for line in GITATTRIBUTES_RULES if line not in existing_stripped]
    if not missing_ga:
        return False, "up-to-date"
    if not dry_run:
        wiki_root.mkdir(parents=True, exist_ok=True)
        new_lines = list(existing_lines) + missing_ga
        ga_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8", newline="\n")
    return True, f"updated .brain-79/.gitattributes (+{len(missing_ga)} rule(s))"


def sync_git_merge_driver(
    project_root: Path,
    *,
    install: bool = True,
    dry_run: bool = False,
) -> tuple[bool, str]:
    """Idempotently configure .brain-79/.gitattributes and local Git merge drivers."""
    wiki_root = project_root / ".brain-79"
    changed = False
    actions: list[str] = []

    # 1. Ensure .brain-79/.gitattributes contains depth-bounded INDEX and drift.lock merge driver rules
    ga_changed, _ = ensure_gitattributes(wiki_root, dry_run=dry_run)
    if ga_changed:
        changed = True
        actions.append("updated .brain-79/.gitattributes")

    # 2. Configure local .git/config merge drivers if inside a Git repository and install=True
    if install:
        from brain79.core.git_ops import git_config_get_local, git_config_set_local
        from brain79.core.git_workspace import is_git_workspace

        if is_git_workspace(project_root):
            drivers = (
                ("brain79-index", MERGE_DRIVER_NAME, MERGE_DRIVER_CMD),
                ("brain79-drift-lock", DRIFT_LOCK_MERGE_DRIVER_NAME, DRIFT_LOCK_MERGE_DRIVER_CMD),
            )
            for drv_key, drv_name, drv_cmd in drivers:
                try:
                    curr_name = git_config_get_local(project_root, f"merge.{drv_key}.name")
                    curr_driver = git_config_get_local(project_root, f"merge.{drv_key}.driver")
                    if curr_name != drv_name or curr_driver != drv_cmd:
                        if not dry_run:
                            git_config_set_local(project_root, f"merge.{drv_key}.name", drv_name)
                            git_config_set_local(project_root, f"merge.{drv_key}.driver", drv_cmd)
                        changed = True
                        actions.append(f"configured local git merge.{drv_key} driver")
                except Exception:
                    pass

    if not changed:
        return False, "Git merge drivers are already configured"
    return True, "; ".join(actions)

PRE_COMMIT_HOOK_SCRIPT = """#!/usr/bin/env bash
# brain-79 pre-commit hook v2
set -e

# Augment PATH so non-interactive shells and GUI clients locate brain79
export PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$XDG_BIN_HOME:$USERPROFILE/.local/bin"

# C-1 lint direction first: NUL-delimited staged wiki paths trigger
# lint --strict independently of drift.lock and of BRAIN79_SKIP_WIKI_CHECK.
STAGED_WIKI=0
while IFS= read -r -d '' entry; do
    if [[ $entry =~ ^\\.brain-79/(.*\\.md|drift\\.lock)$ ]]; then
        STAGED_WIKI=1
        break
    fi
done < <(git diff --cached --name-only -z --no-renames --diff-filter=ACMT)
if [ "$STAGED_WIKI" -eq 1 ]; then
    brain79 --project-root . lint --strict
fi

# C-2..C-8/C-16 stale-set check (read-only; never writes, stages, or commits).
# Bash-level early no-ops run before any interpreter is needed, using only
# bash builtins and git, and only for the C-16-sanctioned skips: the
# BRAIN79_SKIP_WIKI_CHECK=1 bypass (C-5/C-16), a staged .brain-79 markdown
# path disabling the check (C-2), and no .brain-79/drift.lock entry in the
# index (C-8) all exit 0 silently and never require an interpreter. The
# silent empty-stale-set outcome for no staged MDT paths happens later,
# inside the interpreter-resolved python path, after lock validation
# (C-16: a malformed index lock fails closed even with no MDT paths).
if [ "${BRAIN79_SKIP_WIKI_CHECK:-}" = "1" ]; then
    exit 0
fi
STAGED_WIKI_MD=0
while IFS= read -r -d '' entry; do
    if [[ $entry =~ ^\\.brain-79/.*\\.md$ ]]; then
        STAGED_WIKI_MD=1
        break
    fi
done < <(git diff --cached --name-only -z --no-renames)
if [ "$STAGED_WIKI_MD" -eq 1 ]; then
    exit 0
fi
if [ -z "$(git ls-files -- .brain-79/drift.lock)" ]; then
    exit 0
fi

# Resolve the stale-set interpreter from the brain79 executable's shebang
# (the same discovery the C-3 enforcement delegation below uses, including
# the env form), never ambient python3. When the check is actually needed
# (an index lock entry reaches the python path) but no interpreter
# resolves, fail closed with the lock-error surface, defaulting to strict
# (exit 1) because
# the enforcement profile cannot be loaded without an interpreter.
BRAIN79_EXE=$(command -v brain79 || true)
BRAIN79_INTERP=""
if [ -n "$BRAIN79_EXE" ]; then
    IFS= read -r _SHEBANG < "$BRAIN79_EXE" || true
    _SHEBANG="${_SHEBANG%$'\r'}"
    case "$_SHEBANG" in
        '#!'*)
            read -ra _SHEBANG_PARTS <<< "${_SHEBANG#\#!}" || true
            if [ "${#_SHEBANG_PARTS[@]}" -gt 0 ]; then
                case "${_SHEBANG_PARTS[0]}" in
                    */env|env)
                        for _tok in "${_SHEBANG_PARTS[@]:1}"; do
                            case "$_tok" in
                                -*|*=*) continue ;;
                                *) BRAIN79_INTERP="$_tok"; break ;;
                            esac
                        done
                        ;;
                    *)
                        BRAIN79_INTERP="${_SHEBANG_PARTS[0]}"
                        ;;
                esac
            fi
            ;;
    esac
fi
# Validate the shebang result: a binary launcher (e.g. brain79.exe)
# has no shebang, and its first-line token may contain slashes yet
# name no executable — discard it and fall through to the sibling
# and candidate resolution below.
if [ -n "$BRAIN79_INTERP" ]; then
    case "$BRAIN79_INTERP" in
        */*|*\\\\*) ;;
        *)
            _WANT="$BRAIN79_INTERP"
            BRAIN79_INTERP=""
            for _cand in "$_WANT" python3 python python3.exe python.exe; do
                _found=$(command -v "$_cand" || true)
                case "$_found" in
                    *WindowsApps*) continue ;;
                esac
                if [ -n "$_found" ]; then
                    BRAIN79_INTERP="$_found"
                    break
                fi
            done
            ;;
    esac
    if [ -n "$BRAIN79_INTERP" ] && [ ! -x "$BRAIN79_INTERP" ]; then
        BRAIN79_INTERP=""
    fi
fi
if [ -z "$BRAIN79_INTERP" ] && [ -n "$BRAIN79_EXE" ]; then
    # Windows .exe launchers carry no shebang; their venv interpreter
    # sits beside the launcher (Scripts/python.exe layout).
    _EXE_DIR="${BRAIN79_EXE%/*}"
    for _cand in python.exe python3.exe; do
        if [ -x "$_EXE_DIR/$_cand" ]; then
            BRAIN79_INTERP="$_EXE_DIR/$_cand"
            break
        fi
    done
fi
if [ -z "$BRAIN79_INTERP" ]; then
    # Last resort: ambient candidates (skipping the WindowsApps stub).
    for _cand in python3 python python3.exe python.exe; do
        _found=$(command -v "$_cand" || true)
        case "$_found" in
            *WindowsApps*) continue ;;
        esac
        if [ -n "$_found" ]; then
            BRAIN79_INTERP="$_found"
            break
        fi
    done
fi
if [ -z "$BRAIN79_INTERP" ] || [ ! -x "$BRAIN79_INTERP" ]; then
    printf 'brain79 wiki sync check: lock-error\n' >&2
    exit 1
fi
"$BRAIN79_INTERP" - <<'PYEOF'
import hashlib
import json
import os
import re
import stat
import subprocess
import sys

MAX_SIZE = 10485760
DIGEST_RE = re.compile(r'^sha256:[0-9a-f]{16}$')
CHECKLIST = [
    '- Features added, modified, or removed?',
    '- Architecture changes?',
    '- ADR-worthy decisions?',
    '- Product overview (product/overview) update?',
    '- Changelog entry?',
]


def git_bytes(args):
    try:
        res = subprocess.run(['git'] + args, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except Exception:
        return None
    if res.returncode != 0:
        return None
    return res.stdout


def staged_names(diff_filter=None):
    args = ['diff', '--cached', '--name-only', '-z', '--no-renames']
    if diff_filter:
        args.append('--diff-filter=' + diff_filter)
    out = git_bytes(args)
    if out is None:
        return []
    return [os.fsdecode(p) for p in out.split(b'\\0') if p]


def index_entries():
    out = git_bytes(['ls-files', '-s', '-z'])
    entries = {}
    if out is None:
        return entries
    for item in out.split(b'\\0'):
        if not item or b'\\t' not in item:
            continue
        meta, path = item.split(b'\\t', 1)
        parts = meta.split()
        if len(parts) < 2:
            continue
        mode = parts[0].decode('ascii', 'replace')
        oid = parts[1].decode('ascii', 'replace')
        entries[os.fsdecode(path)] = (mode, oid)
    return entries


def enforcement():
    # Delegate to the real loader through brain79's own interpreter: find
    # the brain79 executable on PATH (the C-1 lint branch already depends
    # on it), read its shebang to locate its Python interpreter, and run
    # load_active_schema there. This works even when the hook interpreter
    # (ambient python3) has no PyYAML. Any failure defaults to strict.
    try:
        import shutil

        def _brain79_interpreter():
            exe = shutil.which('brain79')
            if not exe:
                return None
            try:
                with open(exe, 'rb') as fh:
                    first = fh.readline().decode('utf-8', 'replace').strip()
            except Exception:
                return None
            if not first.startswith('#!'):
                # Windows launchers (brain79.exe) have no shebang; the
                # interpreter of the owning venv sits beside the launcher.
                if exe.lower().endswith('.exe'):
                    for cand in ('python.exe', 'python3.exe'):
                        sibling = os.path.join(os.path.dirname(exe), cand)
                        if os.path.isfile(sibling):
                            return sibling
                return None
            parts = first[2:].strip().split()
            if not parts:
                return None
            if parts[0].endswith('env'):
                interp = None
                for tok in parts[1:]:
                    if tok.startswith('-') or '=' in tok:
                        continue
                    interp = tok
                    break
                if interp is None:
                    return None
            else:
                interp = parts[0]
            if '/' not in interp and '\\\\' not in interp:
                resolved = None
                for cand in (interp, 'python3', 'python', 'python3.exe', 'python.exe'):
                    found = shutil.which(cand)
                    if found and 'WindowsApps' not in found:
                        resolved = found
                        break
                interp = resolved or interp
            elif not os.path.isfile(interp):
                # Binary launcher garbage token: fall back to the
                # sibling venv interpreter for .exe launchers.
                interp = None
                if exe.lower().endswith('.exe'):
                    for cand in ('python.exe', 'python3.exe'):
                        sibling = os.path.join(os.path.dirname(exe), cand)
                        if os.path.isfile(sibling):
                            interp = sibling
                            break
            return interp

        interp = _brain79_interpreter()
        if interp is None:
            return 'strict'
        program = (
            'import sys; '
            'from pathlib import Path; '
            'from brain79.core.frontmatter import load_active_schema; '
            'print(load_active_schema(Path(sys.argv[1])).enforcement)'
        )
        wiki_dir = os.path.join(os.getcwd(), '.brain-79')
        res = subprocess.run(
            [interp, '-c', program, wiki_dir],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        if res.returncode != 0:
            return 'strict'
        value = res.stdout.decode('utf-8', 'replace').strip()
        return value if value in ('strict', 'balanced', 'advisory') else 'strict'
    except Exception:
        return 'strict'


def digest_of(data):
    if len(data) > MAX_SIZE:
        return None
    if b'\\x00' in data[:8192]:
        payload = data
    else:
        if data.startswith(b'\\xef\\xbb\\xbf'):
            data = data[3:]
        payload = data.replace(b'\\r\\n', b'\\n')
    return 'sha256:' + hashlib.sha256(payload).hexdigest()[:16]


def has_control(text):
    return any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text)


def valid_rel_path(key, forbid_wiki_prefix):
    if not isinstance(key, str) or not key:
        return False
    if '\\\\' in key or key.startswith('/'):
        return False
    if any(seg in ('', '.', '..') for seg in key.split('/')):
        return False
    if forbid_wiki_prefix and (key == '.brain-79' or key.startswith('.brain-79/')):
        return False
    return True


def validate_lock(data):
    if not isinstance(data, dict) or set(data.keys()) != {'version', 'articles'}:
        return None
    if data['version'] != '2.0' or not isinstance(data['articles'], dict):
        return None
    articles = {}
    for art_key, entry in data['articles'].items():
        if has_control(art_key) or not valid_rel_path(art_key, True):
            return None
        if not isinstance(entry, dict):
            return None
        if not set(entry.keys()).issubset({'digest', 'count', 'targets', 'conflict'}):
            return None
        if not {'digest', 'count', 'targets'}.issubset(set(entry.keys())):
            return None
        digest = entry['digest']
        if not isinstance(digest, str) or not DIGEST_RE.match(digest):
            return None
        count = entry['count']
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            return None
        if not isinstance(entry['targets'], dict):
            return None
        targets = {}
        for t_key, t_val in entry['targets'].items():
            if has_control(t_key) or not valid_rel_path(t_key, False):
                return None
            if not isinstance(t_val, str) or not DIGEST_RE.match(t_val):
                return None
            targets[t_key] = t_val
        if 'conflict' in entry and entry['conflict'] is not True:
            return None
        articles[art_key] = targets
    return articles


def parse_lock(raw_bytes):
    try:
        raw = raw_bytes.decode('utf-8')
    except Exception:
        return None
    if not raw.strip():
        return None

    def no_dups(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError('duplicate key')
            obj[k] = v
        return obj

    def bad_constant(_val):
        raise ValueError('invalid constant')

    try:
        parsed = json.loads(raw, object_pairs_hook=no_dups, parse_constant=bad_constant)
    except Exception:
        return None
    return validate_lock(parsed)


def lock_error(mode):
    sys.stderr.write('brain79 wiki sync check: lock-error\\n')
    return 1 if mode == 'strict' else 0


def current_digest(path, mode, oid):
    if mode not in ('100644', '100755', '120000'):
        return None
    size_out = git_bytes(['cat-file', '-s', oid])
    if size_out is None:
        return None
    try:
        size = int(size_out.strip())
    except Exception:
        return None
    if size > MAX_SIZE:
        return None
    blob = git_bytes(['cat-file', 'blob', oid])
    if blob is None or len(blob) > MAX_SIZE:
        return None
    if mode in ('100644', '100755'):
        return digest_of(blob)
    target = os.fsdecode(blob)
    if os.path.isabs(target):
        joined = target
    else:
        joined = os.path.join(os.path.dirname(path), target)
    try:
        final = os.path.realpath(joined, strict=True)
    except TypeError:
        try:
            final = os.path.realpath(joined)
        except (OSError, RuntimeError, ValueError):
            return None
    except (OSError, RuntimeError, ValueError):
        return None
    top = git_bytes(['rev-parse', '--show-toplevel'])
    root = os.path.realpath(os.fsdecode(top).removesuffix('\\n')) if top else os.path.realpath(os.getcwd())
    if final != root and not final.startswith(root + os.sep):
        return None
    try:
        st = os.stat(final)
    except (OSError, RuntimeError, ValueError):
        return None
    if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_SIZE:
        return None
    try:
        with open(final, 'rb') as fh:
            data = fh.read()
    except (OSError, RuntimeError, ValueError):
        return None
    return digest_of(data)


def main():
    if any(re.fullmatch(r'\\.brain-79/.*\\.md', name) for name in staged_names()):
        return 0
    entries = index_entries()
    if '.brain-79/drift.lock' not in entries:
        return 0
    if os.environ.get('BRAIN79_SKIP_WIKI_CHECK') == '1':
        return 0
    mode = enforcement()
    _lock_mode, lock_oid = entries['.brain-79/drift.lock']
    # No size cap on the lock blob: the 10485760-byte cap in C-2 applies to
    # governed staged blobs and resolved symlink targets only, so a readable
    # lock of any size takes the normal parse/validate path below.
    lock_blob = git_bytes(['cat-file', 'blob', lock_oid])
    if lock_blob is None:
        return lock_error(mode)
    articles = parse_lock(lock_blob)
    if articles is None:
        return lock_error(mode)
    candidates = set(staged_names('MDT'))
    stale = {}
    for article_path in sorted(articles):
        for governed_path, recorded in articles[article_path].items():
            if governed_path not in candidates:
                continue
            if governed_path not in entries:
                stale.setdefault(article_path, set()).add(governed_path)
                continue
            entry_mode, entry_oid = entries[governed_path]
            current = current_digest(governed_path, entry_mode, entry_oid)
            if current is None or current != recorded:
                stale.setdefault(article_path, set()).add(governed_path)
    if not stale:
        return 0
    word = 'block' if mode == 'strict' else 'warn'
    lines = ['brain79 wiki sync check: ' + word]
    for article_path in sorted(stale):
        joined = ', '.join(sorted(stale[article_path]))
        lines.append('stale article: ' + article_path + ' triggered by: ' + joined)
    lines.extend(CHECKLIST)
    lines.append('Skip only this check: BRAIN79_SKIP_WIKI_CHECK=1 git commit')
    if mode == 'strict':
        lines.append('Bypass all hooks: git commit --no-verify')
    sys.stderr.write('\\n'.join(lines) + '\\n')
    return 1 if mode == 'strict' else 0


sys.exit(main())
PYEOF
"""

# Normalize CRLF to LF: on Windows checkouts with autocrlf the source
# file may carry CRLF inside the triple-quoted literal, which would
# embed CR bytes into the installed hook script and break `sh`
# execution (bad interpreter). No-op on LF checkouts.
PRE_COMMIT_HOOK_SCRIPT = PRE_COMMIT_HOOK_SCRIPT.replace("\r\n", "\n")

# C-9: SHA-256 of the raw bytes of the v1 hook template.
PRE_COMMIT_HOOK_V1_SHA256 = "098c5df2c1da2435d0b791a4e40477fbc493755dbf2d62edd1d2b952857f03c0"
_PRE_COMMIT_HOOK_MARKER = b"# brain-79 pre-commit hook"


def classify_pre_commit_hook(hook_path: Path) -> str:
    """Classify a pre-commit hook path by raw bytes and lstat precedence (C-9).

    Returns exactly one of `current`, `missing`, `outdated`,
    `locally-modified`, or `third-party`. Bytes are read without UTF-8
    decoding and without newline normalization; existence and file type
    are determined by lstat, so symlinks are never followed.
    """
    try:
        st = hook_path.lstat()
    except FileNotFoundError:
        return "missing"
    except OSError as exc:
        # ENOTDIR also means the path cannot exist; every other lstat
        # failure (e.g. EACCES on the hooks directory) means a path may
        # exist but cannot be inspected, so it is never `missing`.
        return "missing" if exc.errno == errno.ENOTDIR else "locally-modified"
    if not stat.S_ISREG(st.st_mode):
        return "locally-modified"
    try:
        data = hook_path.read_bytes()
    except OSError:
        return "locally-modified"
    if _PRE_COMMIT_HOOK_MARKER not in data:
        return "third-party"
    if data == PRE_COMMIT_HOOK_SCRIPT.encode():
        return "current"
    if hashlib.sha256(data).hexdigest() == PRE_COMMIT_HOOK_V1_SHA256:
        return "outdated"
    return "locally-modified"


def install_git_hooks(project_root: Path, install: bool = True) -> None:
    """Install .git/hooks/pre-commit if .git directory exists and install is True."""
    sync_git_hooks(project_root, install=install)


from brain79.core.harnesses._delimited import (
    DELIMITED_END_REGEX as AGENTS_END_REGEX,
    DELIMITED_START_REGEX as AGENTS_START_REGEX,
    sync_delimited_file,
)


def sync_agents_manifest(
    project_root: Path,
    version: str | None = None,
    dry_run: bool = False,
) -> tuple[bool, str]:
    """Sync or wrap AGENTS.md protocol instructions inside delimited blocks non-destructively."""
    from brain79 import __version__

    pkg_templates = resources.files("brain79.templates")
    template_raw = (pkg_templates / "AGENTS.md").read_text(encoding="utf-8")
    active_version = version or __version__
    rendered_template = template_raw.replace("{{VERSION}}", active_version)

    manifest_path = project_root / "AGENTS.md"
    return sync_delimited_file(
        manifest_path,
        rendered_template,
        full_initial_content=rendered_template,
        dry_run=dry_run,
        legacy_header="# Brain-79 AI memory protocol",
        legacy_notes_header="## Project notes",
        version=active_version,
        error_code="corrupted_agents_manifest_delimiters",
    )


def _v3_to_v4_schema_text(content: str) -> str:
    """Line-level v3->v4 SCHEMA rewrite (SPEC-202612 C-6): bump only the
    `schema_version` value to 4, drop the `handoff_layout` frontmatter
    line and any `` `handoffs/` `` managed-directory table row, and keep
    every other byte (order, spacing, line endings, extensions) intact.
    No YAML round-trip, no `last_updated` bump, and no synthesized keys on
    this path (subtraction-only): a minimal v3 SCHEMA missing
    `index_layout`/`unknown_key_policy` stays missing them, and the
    up-to-date check in `sync_schema_file` tolerates their absence so a
    second apply stays a no-op. A UTF-8 BOM before the opening delimiter
    is detected and preserved byte-for-byte."""
    out: list[str] = []
    in_frontmatter = False
    seen_opening = False
    for line in content.splitlines(keepends=True):
        stripped = line.strip()
        if not seen_opening and stripped.lstrip("\ufeff") == "---":
            seen_opening = True
            in_frontmatter = True
            out.append(line)
            continue
        if in_frontmatter and stripped == "---":
            in_frontmatter = False
            out.append(line)
            continue
        if in_frontmatter:
            if re.match(r"^handoff_layout\s*:", line):
                continue
            version_match = re.match(r"^(schema_version\s*:\s*)3(?=\s*(?:#.*)?(?:\r?\n)?$)", line)
            if version_match:
                line = line[: version_match.start(1)] + f"{version_match.group(1)}4" + line[version_match.end() :]
            out.append(line)
            continue
        if line.lstrip().startswith("|") and "`handoffs/`" in line:
            continue
        out.append(line)
    return "".join(out)


def sync_schema_file(wiki_root: Path, dry_run: bool = False) -> tuple[bool, str]:
    """Upgrade .brain-79/SCHEMA.md to schema_version 4 while preserving custom types and extensions.

    The retired `handoff_layout` key is stripped (schema v4 carries no
    handoff element); all other keys and extensions are preserved.
    """
    schema_path = wiki_root / "SCHEMA.md"
    if not schema_path.exists():
        return False, "SCHEMA.md does not exist"

    content = schema_path.read_text(encoding="utf-8")
    from brain79.core.frontmatter import (
        CURRENT_SCHEMA_VERSION,
        assert_schema_writable,
        dump_frontmatter,
        parse_frontmatter,
    )

    if not dry_run:
        assert_schema_writable(wiki_root)

    try:
        meta, existing_body = parse_frontmatter(content)
    except Exception:
        meta = {}
        existing_body = content

    profile = str(meta.get("profile", "software")).strip().lower()
    pkg_templates = resources.files("brain79.templates")
    template_name = "SCHEMA_GENERAL.md" if profile == "general" else "SCHEMA.md"
    template_content = (pkg_templates / template_name).read_text(encoding="utf-8")
    template_meta, template_body = parse_frontmatter(template_content)

    raw_ver = meta.get("schema_version", 1)
    if isinstance(raw_ver, int) and not isinstance(raw_ver, bool) and raw_ver == 3:
        # C-6 byte-preservation path: line-level v3->v4 rewrite only. Read
        # with newline="" so CRLF endings (and any BOM) survive untouched;
        # the default text mode would normalize CRLF to LF (F-8).
        with schema_path.open("r", encoding="utf-8", newline="") as handle:
            raw_content = handle.read()
        new_content = _v3_to_v4_schema_text(raw_content)
        if new_content == raw_content:
            return False, "SCHEMA.md is already up-to-date"
        if not dry_run:
            with schema_path.open("w", encoding="utf-8", newline="") as handle:
                handle.write(new_content)
        return True, f"upgraded SCHEMA.md to schema_version {CURRENT_SCHEMA_VERSION} with preserved extensions"
    if (
        isinstance(raw_ver, int)
        and not isinstance(raw_ver, bool)
        and raw_ver >= CURRENT_SCHEMA_VERSION
        # F-13: absence of index_layout/unknown_key_policy is tolerated so
        # a minimal-schema v3->v4 rewrite stays a no-op on the second pass.
        and "handoff_layout" not in meta
    ):
        missing_canonical = [key for key in template_meta if key not in meta]
        # Minimal v3-derived schemas (both layout keys absent) keep the
        # byte-preserving no-op path: synthesizing keys into them would break
        # the v3->v4 line-level rewrite contract (F-13). Any single missing
        # canonical key on an otherwise structured schema is filled.
        if not missing_canonical or (
            "index_layout" not in meta and "unknown_key_policy" not in meta
        ):
            return False, "SCHEMA.md is already up-to-date"
        for key in missing_canonical:
            template_value = template_meta[key]
            meta[key] = list(template_value) if isinstance(template_value, list) else template_value
        filled_content = dump_frontmatter(meta, existing_body)
        if not dry_run:
            schema_path.write_text(filled_content, encoding="utf-8", newline="\n")
        return True, f"filled missing canonical SCHEMA.md keys ({', '.join(missing_canonical)}) from template"

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    template_body = template_body.replace("YYYY-MM-DD", today)

    # Check for trailing custom extensions in existing_body
    ext_pattern = re.compile(r"(?im)^##\s+Project-specific\s+schema\s+extensions\b")
    m_ext = ext_pattern.search(existing_body)
    if m_ext:
        custom_tail = existing_body[m_ext.start() :]
        template_body = template_body.rstrip() + "\n\n" + custom_tail.lstrip()

    meta["schema_version"] = CURRENT_SCHEMA_VERSION
    for template_key, template_value in template_meta.items():
        if template_key == "schema_version":
            continue
        meta.setdefault(
            template_key,
            list(template_value) if isinstance(template_value, list) else template_value,
        )
    meta.pop("handoff_layout", None)
    meta["last_updated"] = today

    new_content = dump_frontmatter(meta, template_body)
    if new_content == content:
        return False, "SCHEMA.md is already up-to-date"

    if not dry_run:
        schema_path.write_text(new_content, encoding="utf-8", newline="\n")
    return True, f"upgraded SCHEMA.md to schema_version {CURRENT_SCHEMA_VERSION} with preserved extensions"


def sync_project_mcp_configs(
    project_root: Path,
    include_desktop: bool = False,
    desktop_config_dir: Path | None = None,
    dry_run: bool = False,
    targets: set[str] | None = None,
) -> list[str]:
    """Configure portable Tier 1 MCP configs and opt-in Tier 2 desktop integrations."""
    changed: list[str] = []
    active_targets = {"mcp_json", "antigravity", "cursor"} if targets is None else targets

    # 1. .mcp.json (Universal / Pi / Claude Code / Zed / OpenCode)
    if "mcp_json" in active_targets:
        mcp_file = project_root / ".mcp.json"
        mcp_data: dict[str, Any] = {}
        if mcp_file.is_file():
            try:
                mcp_data = json.loads(mcp_file.read_text(encoding="utf-8"))
                if not isinstance(mcp_data, dict):
                    print(f"⚠️ Warning: {mcp_file} is not a JSON object. Backing up to {mcp_file}.bak")
                    if not dry_run:
                        mcp_file.rename(mcp_file.with_suffix(".json.bak"))
                    mcp_data = {}
            except json.JSONDecodeError as e:
                print(f"⚠️ Warning: Existing {mcp_file} is invalid JSON ({e}).")
                print(f"  Backing up to {mcp_file.with_suffix('.json.bak')} and creating fresh config.")
                if not dry_run:
                    mcp_file.rename(mcp_file.with_suffix(".json.bak"))
                mcp_data = {}
            except Exception:
                if not dry_run:
                    mcp_file.rename(mcp_file.with_suffix(".json.bak"))
                mcp_data = {}
        elif mcp_file.is_dir():
            print(f"⚠️ Warning: {mcp_file} exists and is a directory. Skipping .mcp.json generation.")

        if not mcp_file.is_dir():
            if "mcpServers" not in mcp_data or not isinstance(mcp_data["mcpServers"], dict):
                mcp_data["mcpServers"] = {}
            mcp_data["mcpServers"]["brain79"] = {
                "command": "brain79",
                "args": ["--project-root", "."],
                "toolPrefix": "none",
            }
            new_raw = json.dumps(mcp_data, indent=2) + "\n"
            old_raw = mcp_file.read_text(encoding="utf-8") if mcp_file.is_file() else None
            if old_raw != new_raw:
                if not dry_run:
                    mcp_file.write_text(new_raw, encoding="utf-8", newline="\n")
                changed.append(".mcp.json")

    # 2. .agents/mcp_config.json (Antigravity agy)
    if "antigravity" in active_targets:
        agents_dir = project_root / ".agents"
        if not dry_run:
            agents_dir.mkdir(exist_ok=True)
        agents_file = agents_dir / "mcp_config.json"
        agents_data: dict[str, Any] = {}
        if agents_file.is_file():
            try:
                agents_data = json.loads(agents_file.read_text(encoding="utf-8"))
                if not isinstance(agents_data, dict):
                    if not dry_run:
                        agents_file.rename(agents_file.with_suffix(".json.bak"))
                    agents_data = {}
            except Exception:
                if not dry_run:
                    agents_file.rename(agents_file.with_suffix(".json.bak"))
                agents_data = {}

        if "mcpServers" not in agents_data or not isinstance(agents_data["mcpServers"], dict):
            agents_data["mcpServers"] = {}
        agents_data["mcpServers"]["brain79"] = {
            "command": "brain79",
            "args": ["--project-root", "."],
        }
        new_raw = json.dumps(agents_data, indent=2) + "\n"
        old_raw = agents_file.read_text(encoding="utf-8") if agents_file.is_file() else None
        if old_raw != new_raw:
            if not dry_run:
                agents_dir.mkdir(exist_ok=True)
                agents_file.write_text(new_raw, encoding="utf-8", newline="\n")
            changed.append(".agents/mcp_config.json")

    # 3. .cursor/mcp.json (Cursor IDE)
    if "cursor" in active_targets:
        cursor_dir = project_root / ".cursor"
        if not dry_run:
            cursor_dir.mkdir(exist_ok=True)
        cursor_file = cursor_dir / "mcp.json"
        cursor_data: dict[str, Any] = {}
        if cursor_file.is_file():
            try:
                cursor_data = json.loads(cursor_file.read_text(encoding="utf-8"))
                if not isinstance(cursor_data, dict):
                    if not dry_run:
                        cursor_file.rename(cursor_file.with_suffix(".json.bak"))
                    cursor_data = {}
            except Exception:
                if not dry_run:
                    cursor_file.rename(cursor_file.with_suffix(".json.bak"))
                cursor_data = {}

        if "mcpServers" not in cursor_data or not isinstance(cursor_data["mcpServers"], dict):
            cursor_data["mcpServers"] = {}
        cursor_data["mcpServers"]["brain79"] = {
            "command": "brain79",
            "args": ["--project-root", "."],
        }
        new_raw = json.dumps(cursor_data, indent=2) + "\n"
        old_raw = cursor_file.read_text(encoding="utf-8") if cursor_file.is_file() else None
        if old_raw != new_raw:
            if not dry_run:
                cursor_dir.mkdir(exist_ok=True)
                cursor_file.write_text(new_raw, encoding="utf-8", newline="\n")
            changed.append(".cursor/mcp.json")

    # 4. .agents/plugins/brain79/ (Native Antigravity agy workspace plugin)
    if "antigravity" in active_targets:
        plugin_dir = project_root / ".agents" / "plugins" / "brain79"
        skill_dir = plugin_dir / "skills" / "brain79-wiki"

        # 4a. plugin.json
        plugin_file = plugin_dir / "plugin.json"
        plugin_data: dict[str, Any] = {}
        if plugin_file.is_dir():
            print(f"⚠️ Warning: {plugin_file} exists and is a directory. Skipping plugin.json generation.")
        else:
            if plugin_file.is_file():
                try:
                    plugin_data = json.loads(plugin_file.read_text(encoding="utf-8"))
                    if not isinstance(plugin_data, dict):
                        if not dry_run:
                            plugin_file.replace(plugin_file.with_suffix(".json.bak"))
                        plugin_data = {}
                except Exception:
                    if not dry_run:
                        plugin_file.replace(plugin_file.with_suffix(".json.bak"))
                    plugin_data = {}

            if not plugin_data.get("name"):
                plugin_data["name"] = "brain79"

            p_new_raw = json.dumps(plugin_data, indent=2) + "\n"
            p_old_raw = plugin_file.read_text(encoding="utf-8") if plugin_file.is_file() else None
            if p_old_raw != p_new_raw:
                if not dry_run:
                    plugin_dir.mkdir(parents=True, exist_ok=True)
                    plugin_file.write_text(p_new_raw, encoding="utf-8", newline="\n")
                changed.append(".agents/plugins/brain79/plugin.json")

        # 4b. mcp_config.json
        plugin_mcp_file = plugin_dir / "mcp_config.json"
        plugin_mcp_data: dict[str, Any] = {}
        if plugin_mcp_file.is_dir():
            print(f"⚠️ Warning: {plugin_mcp_file} exists and is a directory. Skipping mcp_config.json generation.")
        else:
            if plugin_mcp_file.is_file():
                try:
                    plugin_mcp_data = json.loads(plugin_mcp_file.read_text(encoding="utf-8"))
                    if not isinstance(plugin_mcp_data, dict):
                        if not dry_run:
                            plugin_mcp_file.replace(plugin_mcp_file.with_suffix(".json.bak"))
                        plugin_mcp_data = {}
                except Exception:
                    if not dry_run:
                        plugin_mcp_file.replace(plugin_mcp_file.with_suffix(".json.bak"))
                    plugin_mcp_data = {}

            if "mcpServers" not in plugin_mcp_data or not isinstance(plugin_mcp_data["mcpServers"], dict):
                plugin_mcp_data["mcpServers"] = {}
            plugin_mcp_data["mcpServers"]["brain79"] = {
                "command": "brain79",
                "args": ["--project-root", "."],
            }
            pm_new_raw = json.dumps(plugin_mcp_data, indent=2) + "\n"
            pm_old_raw = plugin_mcp_file.read_text(encoding="utf-8") if plugin_mcp_file.is_file() else None
            if pm_old_raw != pm_new_raw:
                if not dry_run:
                    plugin_dir.mkdir(parents=True, exist_ok=True)
                    plugin_mcp_file.write_text(pm_new_raw, encoding="utf-8", newline="\n")
                changed.append(".agents/plugins/brain79/mcp_config.json")

        # 4c. skills/brain79-wiki/SKILL.md
        skill_file = skill_dir / "SKILL.md"
        if skill_file.is_dir():
            print(f"⚠️ Warning: {skill_file} exists and is a directory. Skipping SKILL.md generation.")
        else:
            from brain79 import __version__

            pkg_templates = resources.files("brain79.templates")
            skill_template = (pkg_templates / "SKILL.md").read_text(encoding="utf-8")
            skill_rendered = skill_template.replace("{{VERSION}}", __version__)
            skill_old = skill_file.read_text(encoding="utf-8") if skill_file.is_file() else None
            if skill_old != skill_rendered:
                if not dry_run:
                    skill_dir.mkdir(parents=True, exist_ok=True)
                    skill_file.write_text(skill_rendered, encoding="utf-8", newline="\n")
                changed.append(".agents/plugins/brain79/skills/brain79-wiki/SKILL.md")

    # Tier 2 (Desktop configs, opt-in)
    if include_desktop:
        desktop_targets: list[Path] = []
        if desktop_config_dir:
            desktop_targets.append(desktop_config_dir / "claude_desktop_config.json")
            desktop_targets.append(desktop_config_dir / "mcp_config.json")
        else:
            home = Path.home()
            if sys.platform == "darwin":
                desktop_targets.append(home / "Library/Application Support/Claude/claude_desktop_config.json")
            elif sys.platform == "win32":
                appdata = os.environ.get("APPDATA")
                if appdata:
                    desktop_targets.append(Path(appdata) / "Claude/claude_desktop_config.json")
            else:
                desktop_targets.append(home / ".config/Claude/claude_desktop_config.json")
            desktop_targets.append(home / ".codeium/windsurf/mcp_config.json")

        for cfg in desktop_targets:
            if ".gemini" in cfg.parts:
                continue
            if cfg.parent.exists():
                cfg_data: dict[str, Any] = {}
                is_valid_json = False
                if cfg.is_file():
                    try:
                        cfg_data = json.loads(cfg.read_text(encoding="utf-8"))
                        if isinstance(cfg_data, dict):
                            is_valid_json = True
                        else:
                            cfg_data = {}
                    except Exception:
                        cfg_data = {}

                if "mcpServers" not in cfg_data or not isinstance(cfg_data["mcpServers"], dict):
                    cfg_data["mcpServers"] = {}
                srv_key = f"brain79-{project_root.name}"
                binary_path = shutil.which("brain79") or "brain79"
                cfg_data["mcpServers"][srv_key] = {
                    "command": binary_path,
                    "args": ["--project-root", str(project_root.resolve())],
                }
                new_raw = json.dumps(cfg_data, indent=2) + "\n"
                old_raw = cfg.read_text(encoding="utf-8") if cfg.is_file() else None
                if old_raw != new_raw:
                    if not dry_run:
                        if cfg.is_file() and is_valid_json:
                            try:
                                shutil.copy2(cfg, cfg.with_suffix(".json.bak"))
                            except Exception:
                                pass
                        cfg.write_text(new_raw, encoding="utf-8", newline="\n")
                    changed.append(str(cfg))

    return changed


def sync_git_hooks(project_root: Path, install: bool = True, dry_run: bool = False) -> tuple[bool, str]:
    """Install or upgrade .git/hooks/pre-commit per C-10.

    Installs the v2 template only when the hook path is absent by lstat,
    overwrites a regular-file hook classified `outdated` (OR-ing 0o111
    into its existing mode bits), and preserves `current`,
    `locally-modified`, `third-party`, and non-regular hook paths
    untouched without following symlinks. Writes nothing on dry run,
    when `install` is false, or when no `.git` directory exists.
    """
    git_dir = project_root / ".git"
    if not install or not git_dir.is_dir():
        return False, "no git repository detected"

    hooks_dir = git_dir / "hooks"
    hook_path = hooks_dir / "pre-commit"
    hook_status = classify_pre_commit_hook(hook_path)

    if hook_status == "missing":
        if not dry_run:
            hooks_dir.mkdir(exist_ok=True)
            hook_path.write_bytes(PRE_COMMIT_HOOK_SCRIPT.encode())
            mode = stat.S_IMODE(hook_path.lstat().st_mode)
            hook_path.chmod(mode | 0o111)
        return True, "installed .git/hooks/pre-commit"

    if hook_status == "outdated":
        if not dry_run:
            mode = stat.S_IMODE(hook_path.lstat().st_mode)
            if not mode & 0o200:
                # Read-only outdated hook: grant owner-write only for the
                # duration of the write window.
                hook_path.chmod(mode | 0o200)
            hook_path.write_bytes(PRE_COMMIT_HOOK_SCRIPT.encode())
            # Final mode is exactly the original mode OR 0o111 (C-10); the
            # temporary owner-write grant never survives unless it was
            # already present in the original mode.
            hook_path.chmod(mode | 0o111)
        return True, "updated .git/hooks/pre-commit"

    if hook_status == "current":
        return False, ".git/hooks/pre-commit is already up-to-date"

    if hook_status == "third-party":
        return (
            False,
            "preserved third-party git hook manager; add 'brain79 --project-root . lint --strict' to your hook configuration",
        )

    # locally-modified (including non-regular or unreadable hook paths): preserved.
    return (
        False,
        "preserved locally-modified .git/hooks/pre-commit; brain79 hooks are never overwritten, add 'brain79 --project-root . lint --strict' manually if desired",
    )


def update_project(
    project_root: Path,
    dry_run: bool = False,
    include_desktop: bool = False,
    desktop_config_dir: Path | None = None,
    install_lifecycle_hooks: bool = False,
    install_git_hooks_flag: bool = True,
) -> dict[str, Any]:
    """Non-destructively upgrade project templates, schemas, and multi-harness registrations."""
    from brain79.core.migration import migrate_wiki

    wiki_root = project_root / ".brain-79"
    if not wiki_root.exists():
        return {
            "status": "error",
            "message": f"No .brain-79/ directory found at {project_root}. Run 'brain79 init' first.",
        }
    if not dry_run:
        from brain79.core.frontmatter import assert_schema_writable

        assert_schema_writable(wiki_root)

    manifest_updated, m_msg = sync_agents_manifest(project_root, dry_run=dry_run)
    # F-10: run the C-6 migration BEFORE the standalone SCHEMA sync so a
    # copy failure leaves SCHEMA untouched and an empty legacy handoffs/
    # tree is removed while the v3 trigger still exists (migrate parity
    # for doctor --fix / update-project). migrate_wiki performs the
    # SCHEMA rewrite itself; the sync below then reports up-to-date.
    migration_report = migrate_wiki(wiki_root, dry_run=dry_run)
    schema_updated, s_msg = sync_schema_file(wiki_root, dry_run=dry_run)
    if schema_updated and not dry_run:
        from brain79.core.frontmatter import clear_schema_cache

        clear_schema_cache()
    gitignore_updated, gi_msg = sync_wiki_gitignore(wiki_root, dry_run=dry_run)
    mcp_configs = sync_project_mcp_configs(
        project_root,
        include_desktop=include_desktop,
        desktop_config_dir=desktop_config_dir,
        dry_run=dry_run,
    )
    from brain79.core.harnesses import (
        AntigravityHooksAdapter,
        ClaudeCodeAdapter,
        ClaudeHooksAdapter,
        CopilotAdapter,
        CursorHooksAdapter,
        CursorRulesAdapter,
        get_lifecycle_hook_adapters,
    )

    instruction_harnesses: list[str] = []
    for inst_adapter in (ClaudeCodeAdapter(), CursorRulesAdapter(), CopilotAdapter()):
        instruction_harnesses.extend(inst_adapter.sync(project_root, dry_run=dry_run))

    lifecycle_hooks: list[str] = []
    for hook_adapter in get_lifecycle_hook_adapters():
        if install_lifecycle_hooks or hook_adapter.detect(project_root):
            if isinstance(hook_adapter, (ClaudeHooksAdapter, AntigravityHooksAdapter, CursorHooksAdapter)):
                lifecycle_hooks.extend(hook_adapter.sync(project_root, dry_run=dry_run))
            else:
                lifecycle_hooks.extend(hook_adapter.sync(project_root))

    git_hook_updated, g_msg = sync_git_hooks(project_root, install=install_git_hooks_flag, dry_run=dry_run)
    merge_driver_updated, md_msg = sync_git_merge_driver(project_root, install=True, dry_run=dry_run)

    return {
        "status": "ok",
        "dry_run": dry_run,
        "manifest_updated": manifest_updated,
        "schema_updated": schema_updated,
        "gitignore_updated": gitignore_updated,
        "gitignore": gi_msg,
        "mcp_configs": mcp_configs,
        "instruction_harnesses": instruction_harnesses,
        "lifecycle_hooks": lifecycle_hooks,
        "git_hook": g_msg,
        "merge_driver_updated": merge_driver_updated,
        "merge_driver": md_msg,
        "migration_report": migration_report,
    }


_SEEDED_PRODUCT_SUMMARY = "product overview and domain scope"
_SEEDED_ARCHITECTURE_SUMMARY = "high-level system architecture overview"
_SEEDED_EXCERPT_MAX_CHARS = 300


def _sourced_project_info(project_root: Path) -> tuple[str | None, str | None]:
    """Return (title, first_paragraph) sourced verbatim from project metadata.

    Prefers the README heading and first meaningful paragraph; falls back to
    the project name declared in pyproject.toml / package.json. Any unreadable
    or garbled source yields ``None`` pieces instead of raising.
    """
    title: str | None = None
    paragraph: str | None = None
    for readme_name in ("README.md", "README"):
        readme_path = project_root / readme_name
        if not readme_path.is_file():
            continue
        try:
            lines = readme_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        collected: list[str] = []
        for line in lines:
            stripped = line.strip()
            if title is None:
                heading = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", stripped)
                if heading:
                    title = heading.group(1).strip() or None
                    continue
            if not stripped:
                if collected:
                    break
                continue
            if stripped.startswith("#") or stripped.startswith("[") or stripped.startswith("<"):
                if collected:
                    break
                continue
            collected.append(stripped)
        if collected:
            text = re.sub(r"\s+", " ", " ".join(collected)).strip()
            if len(text) > _SEEDED_EXCERPT_MAX_CHARS:
                cut = text.rfind(" ", 0, _SEEDED_EXCERPT_MAX_CHARS)
                text = text[: cut if cut > 0 else _SEEDED_EXCERPT_MAX_CHARS].rstrip() + "..."
            paragraph = text or None
        if title is not None:
            break
    if title is None:
        pyproject_path = project_root / "pyproject.toml"
        if pyproject_path.is_file():
            try:
                import tomllib

                data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
                name = data.get("project", {}).get("name")
                if isinstance(name, str) and name.strip():
                    title = name.strip()
            except Exception:
                title = None
    if title is None:
        package_path = project_root / "package.json"
        if package_path.is_file():
            try:
                data = json.loads(package_path.read_text(encoding="utf-8"))
                name = data.get("name")
                if isinstance(name, str) and name.strip():
                    title = name.strip()
            except Exception:
                title = None
    return title, paragraph


def _seeded_article_contents(
    project_root: Path, wiki_root: Path, today: str
) -> list[dict[str, str]]:
    """Build the two foundational seed articles for a fresh software wiki."""
    from brain79.core.frontmatter import dump_frontmatter
    from brain79.core.validation import resolve_wiki_rel_posix

    wiki_rel = resolve_wiki_rel_posix(wiki_root, project_root)
    umbrella = f"{wiki_rel}/features/*.md"
    title, paragraph = _sourced_project_info(project_root)

    product_heading = title or "Product overview"
    product_overview = paragraph or "TODO: describe the purpose and scope of this project."
    product_body = (
        f"# {product_heading}\n\n"
        "## Overview\n\n"
        f"{product_overview}\n\n"
        "## Problem\n\n"
        "TODO: describe the problem this project addresses.\n\n"
        "## Scope\n\n"
        "TODO: describe the scope and target users of this project.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )
    product_content = dump_frontmatter(
        {
            "type": "product",
            "summary": _SEEDED_PRODUCT_SUMMARY,
            "applies_to": [umbrella],
            "last_updated": today,
        },
        product_body,
    )

    architecture_heading = f"Architecture — {title}" if title else "Architecture overview"
    architecture_body = (
        f"# {architecture_heading}\n\n"
        "## Overview\n\n"
        "TODO: document the structure of this system.\n\n"
        "## Structure\n\n"
        "TODO: document the main components and boundaries of this system.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )
    architecture_content = dump_frontmatter(
        {
            "type": "architecture",
            "summary": _SEEDED_ARCHITECTURE_SUMMARY,
            "stability": "experimental",
            "applies_to": [umbrella],
            "last_updated": today,
        },
        architecture_body,
    )
    return [
        {"path": "product/overview.md", "content": product_content},
        {"path": "architecture/overview.md", "content": architecture_content},
    ]


def _seed_foundational_articles(project_root: Path, wiki_root: Path, today: str) -> list[str]:
    """Create the foundational articles via the validated batch write path."""
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.wiki import write_many_articles

    clear_schema_cache()
    articles = _seeded_article_contents(project_root, wiki_root, today)
    write_many_articles(articles, wiki_root=wiki_root)
    return [str(article["path"]) for article in articles]


def init_project(
    project_root: Path,
    install_git_hooks_flag: bool = True,
    profile: str = "software",
    auto_git_init: bool = True,
    upgrade: bool = False,
    include_desktop: bool = False,
    harnesses: list[str] | None = None,
    install_merge_driver: bool = True,
    enforcement: str = "strict",
    install_lifecycle_hooks: bool = False,
) -> None:
    """Bootstrap .brain-79/ in a project directory and register MCP configurations."""
    wiki_root = project_root / ".brain-79"
    from brain79.config import get_project_context

    active_ctx = get_project_context()
    if active_ctx is not None and active_ctx.project_root == project_root.resolve():
        wiki_root = active_ctx.wiki_root

    if wiki_root.exists():
        if upgrade:
            from brain79.core.frontmatter import assert_schema_writable

            assert_schema_writable(wiki_root)
            print(f"Upgrading existing project protocol and configurations at {project_root}...")
            update_project(
                project_root,
                include_desktop=include_desktop,
                install_lifecycle_hooks=install_lifecycle_hooks,
                install_git_hooks_flag=install_git_hooks_flag,
            )
            print("Project upgrade complete.")
            return
        else:
            print(f"Wiki already exists at {wiki_root}.")
            print("Run 'brain79 update-project' (or 'brain79 init --upgrade') to sync templates and MCP configs.")
            sync_git_hooks(project_root, install=install_git_hooks_flag)
            return

    profile_clean = profile.strip().lower()
    if profile_clean not in ("software", "general"):
        raise ValueError(f"Unknown profile '{profile}'. Choose 'software' or 'general'.")

    enforcement_clean = enforcement.strip().lower()
    if enforcement_clean not in ("strict", "balanced", "advisory"):
        raise ValueError(f"Unknown enforcement tier '{enforcement}'. Choose 'strict', 'balanced', or 'advisory'.")

    # In software profile, auto-initialize git repository if not already in a git worktree
    if profile_clean == "software" and auto_git_init:
        git_dir = project_root / ".git"
        if not git_dir.exists():
            from brain79.core.git_workspace import is_git_workspace
            if not is_git_workspace(project_root):
                try:
                    from brain79.core.git_ops import git_init

                    git_init(project_root)
                except Exception:
                    pass

    wiki_dirs = WIKI_DIRS_GENERAL if profile_clean == "general" else WIKI_DIRS_SOFTWARE

    # Create directory structure
    for dir_path in wiki_dirs:
        target_dir = wiki_root / dir_path
        target_dir.mkdir(parents=True, exist_ok=True)
        # Keep empty dirs tracked by git
        (target_dir / ".gitkeep").touch()

    # Copy templates
    pkg_templates = resources.files("brain79.templates")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # SCHEMA template selection
    schema_template_name = "SCHEMA_GENERAL.md" if profile_clean == "general" else "SCHEMA.md"
    schema_content = (pkg_templates / schema_template_name).read_text(encoding="utf-8")
    schema_content = schema_content.replace("YYYY-MM-DD", today)
    if enforcement_clean != "strict":
        if "enforcement: strict" in schema_content:
            schema_content = schema_content.replace("enforcement: strict", f"enforcement: {enforcement_clean}", 1)
        else:
            schema_content = schema_content.replace(
                "schema_version: 4\n",
                f"schema_version: 4\nenforcement: {enforcement_clean}\n",
                1,
            )
    (wiki_root / "SCHEMA.md").write_text(schema_content, encoding="utf-8", newline="\n")

    # INDEX template
    index_content = (pkg_templates / "INDEX.md").read_text(encoding="utf-8")
    index_content = index_content.replace("YYYY-MM-DD", today)
    (wiki_root / "INDEX.md").write_text(index_content, encoding="utf-8", newline="\n")

    # Seed foundational articles on fresh software wikis only (SPEC-202612).
    if profile_clean == "software":
        try:
            seeded_paths = _seed_foundational_articles(project_root, wiki_root, today)
        except Exception:
            # Fail closed: remove only the wiki_root this call created so a plain
            # retry of init re-enters the fresh-create path and seeds both articles
            # instead of reporting a half-created wiki as already existing.
            shutil.rmtree(wiki_root, ignore_errors=True)
            from brain79.core.frontmatter import clear_schema_cache

            clear_schema_cache()
            raise
        for seeded_path in seeded_paths:
            print(f"Seeded foundational article: {seeded_path}")

    # Ignore lock, temporary, and derived JSON cache files in wiki_root
    sync_wiki_gitignore(wiki_root)
    cleanup_legacy_inline_locks(wiki_root)

    # Synchronize selected (or all registered) harness adapters via core/harnesses registry
    from brain79.core.harnesses import get_lifecycle_hook_adapters, resolve_harness_selection

    selected_adapters = resolve_harness_selection(harnesses)
    if install_lifecycle_hooks:
        selected_names = {a.name for a in selected_adapters}
        for hook_adapter in get_lifecycle_hook_adapters():
            if hook_adapter.name not in selected_names:
                selected_adapters.append(hook_adapter)
                selected_names.add(hook_adapter.name)
    for adapter in selected_adapters:
        adapter.sync(project_root)

    if include_desktop:
        sync_project_mcp_configs(project_root, include_desktop=True, targets=set())

    # Configure git pre-commit hook and INDEX.md merge driver
    sync_git_hooks(project_root, install=install_git_hooks_flag)
    sync_git_merge_driver(project_root, install=install_merge_driver)

    print(f"Initialized .brain-79/ at {wiki_root}")
    print("Configured Tier 1 MCP harnesses: .mcp.json, .agents/mcp_config.json, .agents/plugins/brain79/, .cursor/mcp.json")
    print("Created/updated AGENTS.md with delimited protocol block")
