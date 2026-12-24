from datetime import datetime, timezone
from importlib import resources
import json
import os
from pathlib import Path
import re
import shutil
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
# brain-79 pre-commit hook: validate wiki changes via lint --strict
set -e

# Augment PATH so non-interactive shells and GUI clients locate brain79
export PATH="$PATH:$HOME/.local/bin:$HOME/.cargo/bin:$XDG_BIN_HOME:$USERPROFILE/.local/bin"

# Find staged wiki files
STAGED=$(git diff --cached --name-only --diff-filter=ACM | grep -E "^\\.brain-79/(.*\\.md|drift\\.lock)$" || true)
if [ -z "$STAGED" ]; then
    exit 0
fi

# Run lint --strict (fails on issues, blocks commit)
brain79 --project-root . lint --strict
"""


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
    """Install or sync .git/hooks/pre-commit while preserving third-party hook managers."""
    git_dir = project_root / ".git"
    if not git_dir.exists() or not install:
        return False, "no git repository detected"

    hooks_dir = git_dir / "hooks"
    if not dry_run:
        hooks_dir.mkdir(exist_ok=True)
    hook_path = hooks_dir / "pre-commit"

    if not hook_path.exists():
        if not dry_run:
            hook_path.write_text(PRE_COMMIT_HOOK_SCRIPT, encoding="utf-8", newline="\n")
            mode = hook_path.stat().st_mode
            hook_path.chmod(mode | 0o111)
        return True, "installed .git/hooks/pre-commit"

    content = hook_path.read_text(encoding="utf-8")
    if "# brain-79 pre-commit hook" in content:
        if content == PRE_COMMIT_HOOK_SCRIPT:
            return False, ".git/hooks/pre-commit is already up-to-date"
        if not dry_run:
            hook_path.write_text(PRE_COMMIT_HOOK_SCRIPT, encoding="utf-8", newline="\n")
            mode = hook_path.stat().st_mode
            hook_path.chmod(mode | 0o111)
        return True, "updated .git/hooks/pre-commit"

    # Third-party hook manager or custom hook
    return (
        False,
        "preserved third-party git hook manager; add 'brain79 --project-root . lint --strict' to your hook configuration",
    )


def update_project(
    project_root: Path,
    dry_run: bool = False,
    include_desktop: bool = False,
    desktop_config_dir: Path | None = None,
    install_lifecycle_hooks: bool = False,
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

    git_hook_updated, g_msg = sync_git_hooks(project_root, dry_run=dry_run)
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
