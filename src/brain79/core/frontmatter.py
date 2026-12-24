import copy
import csv
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
import re
from typing import Any, Literal

import yaml

from brain79.core.locks import BoundedFifoDict


class _UniqueKeySafeLoader(yaml.SafeLoader):
    """YAML safe loader that rejects duplicate keys in mappings."""

    def construct_mapping(self, node: Any, deep: bool = False) -> dict[Any, Any]:
        if not isinstance(node, yaml.MappingNode):
            raise FrontmatterError(f"Expected a mapping node, but found {node.id}")
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in mapping:
                raise FrontmatterError(f"Duplicate YAML key '{key}' in frontmatter.")
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


class FrontmatterError(ValueError):
    """Raised when frontmatter is missing or malformed."""

    pass


CURRENT_SCHEMA_VERSION = 4
MIN_SUPPORTED_SCHEMA_VERSION = 1
CURRENT_HANDOFF_SCHEMA_VERSION = 2

_X_EXTENSION_KEY_RE = re.compile(r"^x_[a-z0-9_]+$")


class ValidationError(ValueError):
    """Raised when wiki validation fails. Has structured attributes for CLI/MCP reporting."""

    def __init__(
        self,
        rule: str,
        path: str,
        message: str,
        actionable: str,
        issues: list[dict[str, str]] | None = None,
        target_type: str | None = None,
    ) -> None:
        super().__init__(message)
        self.rule = rule
        self.path = path
        self.message = message
        self.actionable = actionable
        self.issues = issues or [
            {"rule": rule, "path": path, "message": message, "actionable": actionable}
        ]
        self.target_type = target_type

    def format_user_message(self) -> str:
        if len(self.issues) <= 1:
            res = f"{self.message}\n\nAction: {self.actionable}"
        else:
            lines = [f"Validation failed for '{self.path}' with {len(self.issues)} errors:"]
            for issue in self.issues:
                lines.append(f"- [{issue['rule']}] {issue['message']}")
                lines.append(f"  Fix: {issue['actionable']}")
            res = "\n".join(lines)

        t = self.target_type
        if not t and self.path != "SCHEMA.md":
            try:
                t = infer_type_for_path(self.path)
            except SchemaConfigError:
                t = None
        if t:
            tpl = generate_frontmatter_template(t)
            res += f"\n\nReady-to-paste frontmatter template for '{t}':\n```yaml\n{tpl}\n```"
        return res


class SchemaConfigError(ValidationError):
    """Raised when SCHEMA.md configuration is invalid or unsupported for write."""

    def format_user_message(self) -> str:
        return f"{self.message}\n\nAction: {self.actionable}"


# Status categorization constants
INACTIVE_STATUSES: frozenset[str] = frozenset({
    "superseded",
    "deprecated",
    "rejected",
    "archived",
    "legacy",
})

PRE_IMPLEMENTATION_STATUSES: frozenset[str] = frozenset({
    "proposed",
    "draft",
    "planned",
})

RETIRED_STATUSES: frozenset[str] = INACTIVE_STATUSES - {"legacy"}


def _status_value(meta: dict[str, Any], key: str) -> str:
    return str(meta.get(key) or "").strip().lower()


def is_non_retired(meta: dict[str, Any]) -> bool:
    """Return True when neither status nor stability is retired (legacy counts as present)."""
    return _status_value(meta, "status") not in RETIRED_STATUSES and _status_value(meta, "stability") not in RETIRED_STATUSES


def is_corpus_active(meta: dict[str, Any]) -> bool:
    """Return True when neither status nor stability is inactive (legacy excluded)."""
    return _status_value(meta, "status") not in INACTIVE_STATUSES and _status_value(meta, "stability") not in INACTIVE_STATUSES


def is_strictly_active(meta: dict[str, Any]) -> bool:
    """Return True when neither status nor stability is inactive or pre-implementation."""
    excluded = INACTIVE_STATUSES | PRE_IMPLEMENTATION_STATUSES
    return _status_value(meta, "status") not in excluded and _status_value(meta, "stability") not in excluded


# Built-in Profiles & Ontologies
SOFTWARE_PROFILE_SCHEMA: dict[str, dict[str, Any]] = {
    "navigation": {
        "required": ["type", "last_updated"],
        "optional": ["summary", "index_kind", "section", "shard"],
        "enum": {},
    },
    "handoff": {
        "required": ["type", "session_type", "previous_ref", "last_updated"],
        "optional": [
            "summary",
            "supersedes",
            "related",
            "owner",
            "schema_version",
            "applies_to",
            "created_at",
            "git_branch",
            "git_head",
            "wiki_digest",
            "code_digest",
            "agent_id",
            "worktree_id",
            "session_id",
        ],
        "enum": {
            "session_type": [
                "feature",
                "bugfix",
                "research",
                "brainstorming",
                "architecture",
                "refactor",
                "maintenance",
                "work",
                "general",
                "writing",
                "analysis",
            ],
        },
    },
    "product": {
        "required": ["type", "summary", "last_updated"],
        "optional": [
            "supersedes",
            "related",
            "owner",
            "status",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {"status": ["draft", "active", "archived", "deprecated", "superseded", "legacy"]},
        "required_sections": [["Overview", "Problem", "Executive Summary", "Vision"]],
    },
    "architecture": {
        "required": ["type", "summary", "stability", "last_updated"],
        "optional": [
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {
            "stability": ["experimental", "stable", "archived", "legacy"],
        },
        "required_sections": [["Overview", "General Description", "State"]],
    },
    "feature": {
        "required": ["type", "summary", "status", "version", "last_updated"],
        "optional": [
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {
            "status": ["planned", "in_progress", "shipped", "deprecated", "archived", "legacy"],
        },
        "required_sections": ["Overview"],
    },
    "decision": {
        "required": ["type", "summary", "status", "date", "deciders", "last_updated"],
        "optional": [
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {
            "status": ["proposed", "accepted", "superseded", "rejected", "legacy"],
        },
        "required_sections": ["Status", "Context", "Decision", "Consequences"],
    },
    "changelog": {
        "required": ["type", "summary", "version", "date", "last_updated"],
        "optional": [
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {},
        "required_sections": [],
    },
    "topic": {
        "required": ["type", "summary", "last_updated"],
        "optional": [
            "tags",
            "status",
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {
            "status": ["active", "archived", "draft", "legacy"],
        },
        "required_sections": ["Overview"],
    },
    "raw_session": {
        "required": ["type", "session_id", "session_type", "last_updated"],
        "optional": ["instructions"],
        "enum": {
            "session_type": ["feature", "bugfix", "research", "brainstorming"],
        },
    },
    "raw_commit": {
        "required": ["type", "commit_sha", "last_updated"],
        "optional": [],
        "enum": {},
    },
}

SOFTWARE_LOCATION_TO_TYPE: dict[str, str] = {
    "INDEX.md": "navigation",
    "handoffs": "handoff",
    "topics": "topic",
    "product": "product",
    "architecture": "architecture",
    "features": "feature",
    "decisions": "decision",
    "changelog": "changelog",
    "_raw/sessions": "raw_session",
    "_raw/commits": "raw_commit",
}

GENERAL_PROFILE_SCHEMA: dict[str, dict[str, Any]] = {
    "navigation": {
        "required": ["type", "last_updated"],
        "optional": ["summary", "index_kind", "section", "shard"],
        "enum": {},
    },
    "handoff": {
        "required": ["type", "session_type", "previous_ref", "last_updated"],
        "optional": [
            "summary",
            "supersedes",
            "related",
            "owner",
            "schema_version",
            "applies_to",
            "created_at",
            "git_branch",
            "git_head",
            "wiki_digest",
            "code_digest",
            "agent_id",
            "worktree_id",
            "session_id",
        ],
        "enum": {
            "session_type": ["feature", "bugfix", "research", "brainstorming", "work", "general", "writing", "analysis"],
        },
    },
    "context": {
        "required": ["type", "summary", "last_updated"],
        "optional": [
            "supersedes",
            "related",
            "owner",
            "scope",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {},
        "required_sections": ["Overview"],
    },
    "topic": {
        "required": ["type", "summary", "last_updated"],
        "optional": [
            "status",
            "supersedes",
            "related",
            "owner",
            "tags",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {
            "status": ["draft", "active", "archived", "legacy"],
        },
        "required_sections": ["Overview"],
    },
    "decision": {
        "required": ["type", "summary", "status", "date", "last_updated"],
        "optional": [
            "deciders",
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {
            "status": ["proposed", "accepted", "superseded", "rejected", "legacy"],
        },
        "required_sections": ["Status", "Context", "Decision", "Consequences"],
    },
    "log": {
        "required": ["type", "summary", "date", "last_updated"],
        "optional": [
            "version",
            "supersedes",
            "related",
            "owner",
            "applies_to",
            "applies_to_digest",
            "applies_to_count",
            "allow_overlapping_governance",
        ],
        "enum": {},
        "required_sections": [],
    },
    "raw_session": {
        "required": ["type", "session_id", "session_type", "last_updated"],
        "optional": ["instructions"],
        "enum": {
            "session_type": ["feature", "bugfix", "research", "brainstorming", "work", "general", "writing", "analysis"],
        },
    },
    "raw_commit": {
        "required": ["type", "commit_sha", "last_updated"],
        "optional": [],
        "enum": {},
    },
}

GENERAL_LOCATION_TO_TYPE: dict[str, str] = {
    "INDEX.md": "navigation",
    "handoffs": "handoff",
    "context": "context",
    "topics": "topic",
    "decisions": "decision",
    "log": "log",
    "_raw/sessions": "raw_session",
    "_raw/commits": "raw_commit",
}

# Backward compatibility module-level references (defaults to software profile)
TYPE_SCHEMA = SOFTWARE_PROFILE_SCHEMA
LOCATION_TO_TYPE = SOFTWARE_LOCATION_TO_TYPE


# Backlink standardization defaults
DEFAULT_BACKLINK_LABEL = "← Back to Index"
LEGACY_BACKLINK_MARKERS: tuple[str, ...] = (
    "[← back to index]",
    "[← return to index]",
    "[← volver al índice]",
    "[volver al índice]",
)
_BACKLINK_LINK_RE = re.compile(r"\[[^\]]*\]\([^)]*\)")


def _sanitize_backlink_label(raw: Any) -> str:
    """Validate and sanitize an optional backlink_label, falling back safely."""
    if not isinstance(raw, str):
        return DEFAULT_BACKLINK_LABEL
    cleaned = raw.strip()
    if not cleaned or any(ch in cleaned for ch in ("\n", "\r", "[", "]")):
        return DEFAULT_BACKLINK_LABEL
    return cleaned


VALID_ENFORCEMENT_TIERS: tuple[str, ...] = ("strict", "balanced", "advisory")


@dataclass
class ActiveSchema:
    """Represents a validated, resolved wiki schema profile and custom types."""

    profile: str
    types: dict[str, dict[str, Any]]
    location_to_type: dict[str, str]
    supports_technical_debt_leakage: bool = True
    required_sections: dict[str, list[Any]] = field(default_factory=dict)
    backlink_label: str = DEFAULT_BACKLINK_LABEL
    enforcement: Literal["strict", "balanced", "advisory"] = "strict"
    schema_warnings: list[str] = field(default_factory=list)
    schema_version: int = 1
    index_layout: Literal["flat", "hierarchical"] = "flat"
    index_max_lines: int | None = None
    unknown_key_policy: Literal["strict", "warn"] = "strict"
    handoff_layout: Literal["flat", "scoped"] = "flat"
    foundational_anchor_severity: Literal["info", "warning"] = "info"
    merge_queue: dict[str, Any] = field(default_factory=dict)
    coverage_exclude: list[str] = field(default_factory=list)
    coverage_exclude_present: bool = False

    def __post_init__(self) -> None:
        self.backlink_label = _sanitize_backlink_label(self.backlink_label)
        if not self.required_sections:
            self.required_sections = {
                t: list(cfg.get("required_sections", []))
                for t, cfg in self.types.items()
            }


# In-memory schema cache: (resolved_wiki_root_str, schema_mtime_ns) -> ActiveSchema
_SCHEMA_CACHE: BoundedFifoDict[tuple[str, int], ActiveSchema] = BoundedFifoDict(128)


def clear_schema_cache() -> None:
    """Clear in-memory schema cache (primarily used in tests)."""
    _SCHEMA_CACHE.clear()


def load_active_schema(wiki_root: Path | None = None) -> ActiveSchema:
    """Load and return the active schema for the given wiki root, cached by SCHEMA.md mtime."""
    if wiki_root is None:
        from brain79.config import get_wiki_root

        try:
            wiki_root = get_wiki_root()
        except Exception:
            wiki_root = Path.cwd() / ".brain-79"

    resolved_root = wiki_root.resolve()
    schema_file = resolved_root / "SCHEMA.md"

    mtime_ns = 0
    if schema_file.exists():
        try:
            mtime_ns = schema_file.stat().st_mtime_ns
        except OSError:
            mtime_ns = 0

    cache_key = (str(resolved_root), mtime_ns)
    if cache_key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[cache_key]

    # Resolve schema profile from SCHEMA.md frontmatter or fallback
    profile = "software"
    custom_types: dict[str, Any] = {}
    backlink_label = DEFAULT_BACKLINK_LABEL
    enforcement: Literal["strict", "balanced", "advisory"] = "strict"
    schema_warnings: list[str] = []
    schema_version = 1
    index_layout: Literal["flat", "hierarchical"] = "flat"
    index_max_lines: int | None = None
    unknown_key_policy: Literal["strict", "warn"] = "strict"
    handoff_layout: Literal["flat", "scoped"] = "flat"
    foundational_anchor_severity: Literal["info", "warning"] = "info"
    merge_queue: dict[str, Any] = {}
    coverage_exclude: list[str] = []
    coverage_exclude_present = False

    if schema_file.exists():
        content = _normalize_content(schema_file.read_text(encoding="utf-8"))
        if content.startswith("---\n"):
            try:
                meta, _ = parse_frontmatter(content)
            except FrontmatterError as exc:
                raise SchemaConfigError(
                    rule="schema_config_invalid",
                    path="SCHEMA.md",
                    message=f"Malformed SCHEMA.md frontmatter: {exc}",
                    actionable="Fix YAML syntax in .brain-79/SCHEMA.md frontmatter.",
                ) from exc

            if meta:
                raw_sv = meta.get("schema_version")
                if raw_sv is not None:
                    if isinstance(raw_sv, bool) or not isinstance(raw_sv, int) or raw_sv < MIN_SUPPORTED_SCHEMA_VERSION:
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message=f"Invalid schema_version '{raw_sv}' in SCHEMA.md; expected integer >= {MIN_SUPPORTED_SCHEMA_VERSION}.",
                            actionable=f"Set 'schema_version' in .brain-79/SCHEMA.md to an integer >= {MIN_SUPPORTED_SCHEMA_VERSION}.",
                        )
                    schema_version = raw_sv

                raw_layout = meta.get("index_layout")
                if raw_layout is not None:
                    if not isinstance(raw_layout, str) or raw_layout.strip() not in ("flat", "hierarchical"):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message=f"Invalid index_layout '{raw_layout}' in SCHEMA.md; expected 'flat' or 'hierarchical'.",
                            actionable="Set 'index_layout' in .brain-79/SCHEMA.md to 'flat' or 'hierarchical'.",
                        )
                    index_layout = "hierarchical" if raw_layout.strip() == "hierarchical" else "flat"
                else:
                    index_layout = "hierarchical" if schema_version >= 3 else "flat"

                raw_max_lines = meta.get("index_max_lines")
                if raw_max_lines is not None:
                    if isinstance(raw_max_lines, bool) or not isinstance(raw_max_lines, int) or not (50 <= raw_max_lines <= 500):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message=f"Invalid index_max_lines '{raw_max_lines}' in SCHEMA.md; expected integer in [50, 500].",
                            actionable="Set 'index_max_lines' in .brain-79/SCHEMA.md to an integer between 50 and 500.",
                        )
                    index_max_lines = raw_max_lines

                raw_ukp = meta.get("unknown_key_policy")
                if raw_ukp is not None:
                    if not isinstance(raw_ukp, str) or raw_ukp.strip() not in ("strict", "warn"):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message=f"Invalid unknown_key_policy '{raw_ukp}' in SCHEMA.md; expected 'strict' or 'warn'.",
                            actionable="Set 'unknown_key_policy' in .brain-79/SCHEMA.md to 'strict' or 'warn'.",
                        )
                    unknown_key_policy = "warn" if raw_ukp.strip() == "warn" else "strict"

                raw_hl = meta.get("handoff_layout")
                if raw_hl is not None:
                    if not isinstance(raw_hl, str) or raw_hl.strip() not in ("flat", "scoped"):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message=f"Invalid handoff_layout '{raw_hl}' in SCHEMA.md; expected 'flat' or 'scoped'.",
                            actionable="Set 'handoff_layout' in .brain-79/SCHEMA.md to 'flat' or 'scoped'.",
                        )
                    handoff_layout = "scoped" if raw_hl.strip() == "scoped" else "flat"
                else:
                    # Dual-read retention (S2): absent key on v4 wikis keeps
                    # the scoped default internally; writers/templates no
                    # longer emit/advertise the key (C-4). Revisited at S4.
                    handoff_layout = "scoped" if schema_version >= 3 else "flat"

                raw_fas = meta.get("foundational_anchor_severity")
                if raw_fas is not None:
                    if isinstance(raw_fas, bool) or not isinstance(raw_fas, str) or raw_fas.strip() not in ("info", "warning"):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message=f"Invalid foundational_anchor_severity '{raw_fas}' in SCHEMA.md; expected 'info' or 'warning'.",
                            actionable="Set 'foundational_anchor_severity' in .brain-79/SCHEMA.md to 'info' or 'warning'.",
                        )
                    foundational_anchor_severity = "warning" if raw_fas.strip() == "warning" else "info"

                raw_mq = meta.get("merge_queue")
                if raw_mq is not None:
                    if not isinstance(raw_mq, dict):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message="Invalid merge_queue in SCHEMA.md; expected a YAML mapping.",
                            actionable="Set 'merge_queue' in .brain-79/SCHEMA.md to a YAML mapping or remove it.",
                        )
                    merge_queue = copy.deepcopy(raw_mq)

                if "coverage_exclude" in meta:
                    raw_ce = meta.get("coverage_exclude")
                    if not isinstance(raw_ce, list) or any(not isinstance(item, str) for item in raw_ce):
                        raise SchemaConfigError(
                            rule="schema_config_invalid",
                            path="SCHEMA.md",
                            message="Invalid coverage_exclude in SCHEMA.md; expected a YAML list of strings.",
                            actionable="Set 'coverage_exclude' in .brain-79/SCHEMA.md to a list of pattern strings or remove it.",
                        )
                    coverage_exclude = list(raw_ce)
                    coverage_exclude_present = True

                raw_profile = meta.get("profile", "software")
                profile = str(raw_profile).strip().lower() if raw_profile is not None else "software"
                if "custom_types" in meta and isinstance(meta["custom_types"], dict):
                    custom_types = meta["custom_types"]
                if "backlink_label" in meta:
                    backlink_label = _sanitize_backlink_label(meta.get("backlink_label"))
                if "enforcement" in meta and meta.get("enforcement") is not None:
                    raw_enf = str(meta.get("enforcement")).strip().lower()
                    if raw_enf == "strict":
                        enforcement = "strict"
                    elif raw_enf == "balanced":
                        enforcement = "balanced"
                    elif raw_enf == "advisory":
                        enforcement = "advisory"
                    else:
                        enforcement = "strict"
                        schema_warnings.append(
                            f"Invalid enforcement tier '{meta.get('enforcement')}' in SCHEMA.md; falling back to 'strict'. Valid values: strict, balanced, advisory."
                        )

    # Base profile selection
    if profile == "general":
        base_types = {k: {**v} for k, v in GENERAL_PROFILE_SCHEMA.items()}
        base_loc = {**GENERAL_LOCATION_TO_TYPE}
        supports_td = False
    else:
        profile = "software"
        base_types = {k: {**v} for k, v in SOFTWARE_PROFILE_SCHEMA.items()}
        base_loc = {**SOFTWARE_LOCATION_TO_TYPE}
        supports_td = True

    # Integrate custom_types
    for custom_name, custom_cfg in custom_types.items():
        if not isinstance(custom_cfg, dict):
            continue
        req = custom_cfg.get("required", ["type", "summary", "last_updated"])
        if "type" not in req:
            req.insert(0, "type")
        if "summary" not in req:
            req.insert(1, "summary")
        if "last_updated" not in req:
            req.append("last_updated")

        opt = custom_cfg.get("optional", ["supersedes", "related", "owner"])
        enums = custom_cfg.get("enum", {})
        dir_name = custom_cfg.get("directory", custom_name)
        req_sections = custom_cfg.get("required_sections", ["Overview"])

        base_types[custom_name] = {
            "required": req,
            "optional": opt,
            "enum": enums,
            "required_sections": req_sections,
        }
        base_loc[dir_name] = custom_name

    # Dual-read scoping (SPEC-202612 S2, fix-s2-c1 F-4/F-5): the `handoff`
    # type stays registered so legacy files keep validating, but the
    # `handoffs` managed location is registered only for schema_version
    # <= 3 wikis. A v4 wiki therefore shows no handoffs row in orient,
    # rejects handoffs/ writes as an unknown location, and no longer
    # requires the directory (doctor exempted separately); an unmigrated
    # v3 wiki keeps the legacy row and dual-read behavior (C-5). Full
    # registration removal is revisited at S4/S5.
    if schema_version >= 4:
        base_loc.pop("handoffs", None)

    active = ActiveSchema(
        profile=profile,
        types=base_types,
        location_to_type=base_loc,
        supports_technical_debt_leakage=supports_td,
        backlink_label=backlink_label,
        enforcement=enforcement,
        schema_warnings=schema_warnings,
        schema_version=schema_version,
        index_layout=index_layout,
        index_max_lines=index_max_lines,
        unknown_key_policy=unknown_key_policy,
        handoff_layout=handoff_layout,
        foundational_anchor_severity=foundational_anchor_severity,
        merge_queue=merge_queue,
        coverage_exclude=coverage_exclude,
        coverage_exclude_present=coverage_exclude_present,
    )
    _SCHEMA_CACHE[cache_key] = active
    return active


def assert_schema_writable(wiki_root: Path | None = None) -> ActiveSchema:
    """Ensure the repository schema_version is writable by this brain79 binary."""
    schema = load_active_schema(wiki_root)
    if schema.schema_version > CURRENT_SCHEMA_VERSION:
        raise SchemaConfigError(
            rule="schema_version_unsupported_write",
            path="SCHEMA.md",
            message=(
                f"Repository SCHEMA.md declares schema_version={schema.schema_version}, "
                f"which is newer than this brain79 binary (supports up to schema_version={CURRENT_SCHEMA_VERSION})."
            ),
            actionable="Upgrade brain79 (`uv tool upgrade brain79` or `pip install -U brain79`) before modifying this wiki.",
        )
    return schema


# Allowed unknown keys (for backward compatibility with bootstrap metadata and force skip)
ALLOWED_UNKNOWN_KEYS: set[str] = {
    "bootstrap",
    "generated_by",
    "generated_at",
    "project_type",
    "force_validation_skipped",
    "summary",
    "title",
    "tags",
    "created",
    "applies_to_digest",
    "applies_to_count",
    "allow_overlapping_governance",
}


def infer_type_for_path(path: str, schema: ActiveSchema | None = None) -> str | None:
    """Infer expected frontmatter type from relative file path."""
    active_loc = schema.location_to_type if schema else load_active_schema().location_to_type
    rel = Path(path).as_posix()
    for prefix, expected_type in active_loc.items():
        if rel == prefix or rel.startswith(prefix + "/"):
            return expected_type
    return None


def generate_frontmatter_template(
    target_type: str, schema: ActiveSchema | None = None, *, wiki_rel: str | None = None
) -> str:
    """Generate a ready-to-paste frontmatter snippet for target type."""
    today = date.today().isoformat()
    active_schema = schema if schema is not None else load_active_schema()
    active_types = active_schema.types
    applies_line = "applies_to:\n  - <path/or/glob>\n" if active_schema.profile == "software" else ""

    if target_type == "feature":
        return f"---\ntype: feature\nsummary: <one-line summary of feature>\nstatus: planned  # <planned|in_progress|shipped|deprecated|archived|legacy>\nversion: 0.1.0\n{applies_line}last_updated: {today}\n---"
    elif target_type == "decision":
        dec_schema = active_types.get("decision", {})
        has_deciders = "deciders" in dec_schema.get("required", [])
        deciders_line = "deciders: [author]\n" if has_deciders else ""
        return f"---\ntype: decision\nsummary: <one-line summary of decision>\nstatus: proposed  # <proposed|accepted|superseded|rejected|legacy>\ndate: {today}\n{deciders_line}last_updated: {today}\n---"
    elif target_type == "architecture":
        return f"---\ntype: architecture\nsummary: <one-line summary of architecture>\nstability: experimental  # <experimental|stable|archived|legacy>\n{applies_line}last_updated: {today}\n---"
    elif target_type == "product":
        if active_schema.profile != "software":
            return f"---\ntype: product\nsummary: <one-line summary of product vision or domain>\nlast_updated: {today}\n---"
        resolved_wiki_rel = wiki_rel
        if resolved_wiki_rel is None:
            resolved_wiki_rel = ".brain-79"
            try:
                from brain79.config import get_project_context, get_project_root, get_wiki_root
                from brain79.core.validation import resolve_wiki_rel_posix

                ctx = get_project_context()
                if ctx is not None:
                    resolved_wiki_rel = resolve_wiki_rel_posix(ctx.wiki_root, ctx.project_root)
                else:
                    resolved_wiki_rel = resolve_wiki_rel_posix(get_wiki_root(), get_project_root())
            except Exception:
                resolved_wiki_rel = ".brain-79"
        return f"---\ntype: product\nsummary: <one-line summary of product vision or domain>\napplies_to:\n  - \"{resolved_wiki_rel}/features/*.md\"\nlast_updated: {today}\n---"
    elif target_type == "context":
        return f"---\ntype: context\nsummary: <one-line summary of project context or goals>\nlast_updated: {today}\n---"
    elif target_type == "topic":
        return f"---\ntype: topic\nsummary: <one-line summary of topic or research>\nstatus: active  # <draft|active|archived|legacy>\nlast_updated: {today}\n---"
    elif target_type == "log":
        return f"---\ntype: log\nsummary: <one-line summary of log entry>\ndate: {today}\nlast_updated: {today}\n---"
    elif target_type == "changelog":
        return f"---\ntype: changelog\nsummary: <one-line summary of changelog>\nversion: 0.1.0\ndate: {today}\nlast_updated: {today}\n---"
    elif target_type == "navigation":
        return f"---\ntype: navigation\nlast_updated: {today}\n---"
    elif target_type == "handoff":
        return f"---\ntype: handoff\nsession_type: feature  # <feature|bugfix|research|brainstorming>\nprevious_ref: latest\nlast_updated: {today}\n---"
    else:
        # Dynamic template for custom types
        cfg = active_types.get(target_type, {})
        lines = ["---", f"type: {target_type}", "summary: <one-line summary>"]
        for req in cfg.get("required", []):
            if req not in ("type", "summary", "last_updated"):
                enum_opts = cfg.get("enum", {}).get(req)
                comment = f"  # <{'|'.join(enum_opts)}>" if enum_opts else ""
                val = enum_opts[0] if enum_opts else f"<{req}>"
                lines.append(f"{req}: {val}{comment}")
        lines.append(f"last_updated: {today}")
        lines.append("---")
        return "\n".join(lines)


_YAML_NUMERIC_RE = re.compile(r"^[+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?$|^0[xXoObB][0-9a-fA-F_]+$")
_YAML_BOOL_NULL_WORDS = frozenset({"true", "false", "yes", "no", "on", "off", "y", "n", "null", "~"})


def _format_yaml_scalar(val: Any) -> str:
    """Serialize a scalar value into a YAML-safe representation without losing type."""
    import json

    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    s_val = str(val)
    needs_quote = (
        s_val == ""
        or "\n" in s_val
        or "\r" in s_val
        or s_val != s_val.strip()
        or s_val.lower() in _YAML_BOOL_NULL_WORDS
        or bool(_YAML_NUMERIC_RE.fullmatch(s_val))
        or any(ch in s_val for ch in (":", "`", "*", "&", "#", "{", "}", "[", "]", "%", "@", "!", "'", '"', "|", ">", ","))
    )
    if needs_quote:
        return json.dumps(s_val, ensure_ascii=False)
    return s_val


def dump_frontmatter(meta: dict[str, Any], body: str) -> str:
    """Format metadata dictionary and body into markdown with YAML frontmatter."""
    lines = ["---"]
    for k, v in meta.items():
        if isinstance(v, dict) or (isinstance(v, list) and any(isinstance(item, (dict, list)) for item in v)):
            dumped_block = yaml.safe_dump(
                {k: v},
                sort_keys=False,
                allow_unicode=True,
                default_flow_style=False,
            ).rstrip("\n")
            lines.append(dumped_block)
        elif isinstance(v, list):
            if not v:
                lines.append(f"{k}: []")
            else:
                lines.append(f"{k}:")
                for item in v:
                    lines.append(f"  - {_format_yaml_scalar(item)}")
        else:
            lines.append(f"{k}: {_format_yaml_scalar(v)}")
    lines.append("---")
    lines.append("")
    clean_body = body.lstrip("\n")
    return "\n".join(lines) + ("\n" + clean_body if clean_body else "")


_PROTECTED_PROPER_NOUNS = {
    "Python",
    "Windows",
    "Linux",
    "macOS",
    "Git",
    "GitHub",
    "Hatchling",
    "Brain-79",
    "Docker",
    "SQLite",
    "FastAPI",
    "Pydantic",
}


def sanitize_summary(summary_text: str) -> str:
    """Sanitize summary text into a clean single line safe for frontmatter serialization.

    Prevents raw newlines, leading/trailing whitespace, and ensures text starting/ending
    with brackets is not accidentally deserialized as a YAML list by parse_frontmatter.
    Normalizes initial word to sentence case (lowercase) while preserving uppercase acronyms,
    camelCase identifiers, and known proper nouns.
    """
    clean = " ".join(summary_text.replace("\r", " ").replace("\n", " ").split()).strip()
    if not clean:
        return ""

    # Normalization of initial word to lowercase for sentence case compliance
    words = clean.split(" ", 1)
    first_word = words[0]
    if first_word not in _PROTECTED_PROPER_NOUNS:
        is_acronym = first_word.isupper() and len(first_word) >= 2
        has_internal_upper = any(c.isupper() for c in first_word[1:])
        if not is_acronym and not has_internal_upper and first_word[0].isupper():
            clean = clean[0].lower() + clean[1:]

    # If the text starts with '[' and ends with ']' or contains quotes, quote it safely
    # so YAML parsers treat it strictly as a string, not an inline list.
    if clean.startswith("[") and clean.endswith("]"):
        clean = f'"{clean}"'

    return clean


def autofill_deterministic_fields(
    meta: dict[str, Any],
    path: str,
    body: str = "",
    schema: ActiveSchema | None = None,
) -> dict[str, Any]:
    """Auto-fill deterministic frontmatter fields and strip hallucinated keys."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    active = schema or load_active_schema()
    active_types = active.types

    from brain79.core.navigation import extract_title_and_summary, is_index_path

    is_idx = is_index_path(path)

    # 1. Infer type if missing (for non-INDEX files)
    if ("type" not in meta or not meta["type"]) and not is_idx:
        inferred = infer_type_for_path(path, schema=active)
        if inferred:
            meta["type"] = inferred

    # 2. Auto-fill summary if missing from body if available
    if ("summary" not in meta or not meta["summary"]) and not is_idx and body:
        _, extracted_summary = extract_title_and_summary(body)
        if extracted_summary:
            meta["summary"] = sanitize_summary(extracted_summary)
    elif "summary" in meta and meta["summary"] and isinstance(meta["summary"], str):
        meta["summary"] = sanitize_summary(meta["summary"])

    # 3. Set last_updated to today if missing or empty
    if "last_updated" not in meta or not meta["last_updated"]:
        meta["last_updated"] = today

    # 4. Default date to today if 'date' is required or accepted on this type
    declared_type = meta.get("type")
    type_cfg = active_types.get(declared_type, {}) if declared_type else {}
    if ("date" in type_cfg.get("required", []) or declared_type in ("decision", "changelog", "log")) and "date" not in meta:
        meta["date"] = today

    # 5. Sensible defaults for status, version, stability
    if declared_type == "topic" and "status" not in meta:
        meta["status"] = "active"
    elif declared_type == "feature":
        if "status" not in meta:
            meta["status"] = "planned"
        if "version" not in meta:
            meta["version"] = "0.1.0"
    elif declared_type == "architecture":
        if "stability" not in meta:
            meta["stability"] = "experimental"

    # 6. Strip commonly hallucinated keys only if they are NOT allowed in the active type
    allowed_keys = set(type_cfg.get("required", [])) | set(type_cfg.get("optional", []))
    for candidate in ("title", "tags", "created"):
        if candidate not in allowed_keys:
            meta.pop(candidate, None)

    return meta


def generate_document_skeleton(target_type: str, schema: ActiveSchema | None = None) -> str:
    """Generate a full markdown document skeleton (frontmatter + H1 + H2 sections + backlink)."""
    active = schema or load_active_schema()
    fm_template = generate_frontmatter_template(target_type, schema=active)

    type_title = target_type.replace("_", " ").title()
    lines = [
        fm_template,
        "",
        f"# {type_title} Title",
        "",
    ]

    type_cfg = active.types.get(target_type, {})
    req_sections = type_cfg.get("required_sections", [])
    for sec in req_sections:
        sec_name = sec if isinstance(sec, str) else sec[0]
        lines.append(f"## {sec_name}")
        lines.append("")
        lines.append(f"<!-- Detail {sec_name.lower()} here -->")
        lines.append("")

    # If it's a subfolder type, include the backlink footer
    is_subfolder = False
    for folder, t in active.location_to_type.items():
        if t == target_type and folder != "INDEX.md" and not folder.startswith("_raw") and folder != "handoffs":
            is_subfolder = True
            break

    if is_subfolder:
        lines.append("---")
        lines.append("")
        lines.append(f"[{active.backlink_label}](../INDEX.md)")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def _mask_code_fences_text(content: str) -> str:
    """Mask text inside fenced code blocks with spaces to avoid false positive pattern matches."""
    lines = content.split("\n")
    in_fence = False
    fence_char: str | None = None
    masked: list[str] = []
    for line in lines:
        stripped = line.lstrip()
        if not in_fence:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                fence_char = stripped[:3]
                in_fence = True
            masked.append(line)
        else:
            if fence_char and stripped.startswith(fence_char):
                fence_char = None
                in_fence = False
                masked.append(line)
            else:
                masked.append(" " * len(line))
    return "\n".join(masked)


def normalize_backlink_footer(
    body: str,
    rel_path: str,
    *,
    backlink_label: str | None = None,
    canonicalize_legacy: bool = False,
) -> str:
    """Ensure standard backlink navigation footer exists at the tail of articles.

    INDEX.md, SCHEMA.md, and anything under _raw/ or handoffs/ are excluded from backlink injection.
    Root files (e.g. root-overview.md) receive [{label}](INDEX.md).
    Subfolder files receive relative traversal [{label}](../INDEX.md).
    Existing backlinks referencing ../INDEX.md inside root files are rewritten to INDEX.md.
    When canonicalize_legacy=True, recognized legacy markers in the tail are rewritten to
    [{label}]({rel_to_index}) without duplicating horizontal rules.
    """
    label = _sanitize_backlink_label(backlink_label) if backlink_label is not None else DEFAULT_BACKLINK_LABEL
    active_marker = f"[{label}]".lower()
    backlink_markers = tuple(dict.fromkeys((active_marker, *LEGACY_BACKLINK_MARKERS)))

    from brain79.core.navigation import is_index_path

    clean_rel = rel_path.strip().lstrip("/")
    parts = Path(clean_rel).parts
    is_idx = is_index_path(clean_rel)
    if is_idx:
        return body

    is_root_file = len(parts) <= 1 or clean_rel == "SCHEMA.md"

    # Rewrite invalid ../INDEX.md in root files
    if is_root_file and body.strip():
        masked = _mask_code_fences_text(body)
        masked_lines = masked.splitlines()
        body_lines = body.splitlines()

        non_empty_indices = [i for i, line in enumerate(masked_lines) if line.strip()]
        tail_indices = non_empty_indices[-5:] if non_empty_indices else []

        for idx in tail_indices:
            m_line = masked_lines[idx].lower()
            if any(marker in m_line for marker in backlink_markers) and "](../index.md)" in m_line:
                if "](../INDEX.md)" in body_lines[idx]:
                    body_lines[idx] = body_lines[idx].replace("](../INDEX.md)", "](INDEX.md)")
                    body = "\n".join(body_lines) + ("\n" if body.endswith("\n") else "")
                    masked = _mask_code_fences_text(body)
                    masked_lines = masked.splitlines()

    if clean_rel == "SCHEMA.md" or (parts and parts[0] in ("_raw", "handoffs")):
        return body

    stripped_body = body.strip()
    if not stripped_body:
        return body

    rel_to_index = "INDEX.md" if is_root_file else ("../" * (len(parts) - 1)) + "INDEX.md"
    canonical_link = f"[{label}]({rel_to_index})"

    # Check if backlink is already present at the tail of the document outside code fences
    masked = _mask_code_fences_text(body)
    masked_lines = masked.splitlines()
    body_lines = body.splitlines()
    non_empty_indices = [i for i, line in enumerate(masked_lines) if line.strip()]
    tail_indices = non_empty_indices[-5:] if non_empty_indices else []

    matched_tail_indices = [
        idx
        for idx in tail_indices
        if any(marker in masked_lines[idx].strip().lower() for marker in backlink_markers)
    ]
    if matched_tail_indices:
        if canonicalize_legacy:
            changed = False
            for idx in matched_tail_indices:
                original_line = body_lines[idx]
                updated_line = _BACKLINK_LINK_RE.sub(
                    lambda m: canonical_link
                    if any(m.group(0).lower().startswith(marker) for marker in backlink_markers)
                    else m.group(0),
                    original_line,
                )
                if updated_line != original_line:
                    body_lines[idx] = updated_line
                    changed = True
            if changed:
                return "\n".join(body_lines) + ("\n" if body.endswith("\n") else "")
        return body

    body_rstrip = body.rstrip()
    if body_rstrip.endswith("---"):
        return f"{body_rstrip}\n\n{canonical_link}\n"
    else:
        return f"{body_rstrip}\n\n---\n\n{canonical_link}\n"
_BULLET_COLON_RE = re.compile(
    r"^(\s*(?:[-*+]|\d+\.)\s+)\*\*(.+?)\*\*(:?)\s+(.*)$"
)
_WORD_RE = re.compile(r"^([A-ZÁÉÍÓÚÑa-záéíóúñ]+)(.*)$")
_FIRST_TOKEN_CORE_RE = re.compile(
    r"^([A-Za-zÁÉÍÓÚÑáéíóúñ]+(?:-[A-Za-zÁÉÍÓÚÑáéíóúñ]+)*(?:'s)?)(.*)$", re.DOTALL
)
_PROPER_NOUN_CORES: frozenset[str] = frozenset(
    {"Python", "Linux", "macOS", "Docker", "Stripe", "FastMCP", "Tree-sitter"}
)


def _lowercase_bullet_colon_core(rest: str) -> str:
    """Lowercase the first-token core after a bold-label colon unless exempt (C-37)."""
    match = _FIRST_TOKEN_CORE_RE.match(rest)
    if not match:
        return rest
    core, tail = match.group(1), match.group(2)
    if not core or not core[0].isalpha():
        return rest
    core_wo_possessive = core[:-2] if core.endswith("'s") else core
    if core_wo_possessive in _PROPER_NOUN_CORES:
        return rest
    if any(segment in _PROPER_NOUN_CORES for segment in core_wo_possessive.split("-")):
        return rest
    letters = [ch for ch in core_wo_possessive if ch.isalpha()]
    if len(letters) >= 2 and all(ch.isupper() for ch in letters):
        return rest
    if len(letters) == 1:
        return rest
    tokens = rest.split()
    if len(tokens) >= 3 and tokens[1][:1].isupper() and tokens[2][:1].isupper():
        return rest
    return core.lower() + tail

_SAFE_LOWERCASE_AFTER_COLON: frozenset[str] = frozenset({
    # Spanish common verbs
    "es", "son", "fue", "fueron", "era", "eran", "ha", "han", "hay",
    "tiene", "tienen", "tuvo", "tuvieron", "llega", "llegan", "llegó", "llego",
    "logra", "logran", "logró", "logro", "incluye", "incluyen", "permite", "permiten",
    "provee", "proveen", "proporciona", "requiere", "requieren", "representa",
    "consiste", "comenzó", "comenzo", "terminó", "termino", "empató", "empato",
    "ganó", "gano", "perdió", "perdio", "supera", "superó", "supero", "utiliza",
    "usa", "debe", "pueden", "puede", "establece", "adopta", "define",
    "presenta", "muestra", "ofrece", "cuenta", "cumple", "destaca", "combina",
    "sirve", "actúa", "actua", "facilita", "garantiza", "asegura",
    # Spanish prepositions, articles, adjectives, adverbs & conjunctions
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "en",
    "con", "por", "para", "sobre", "tras", "según", "segun", "hacia", "desde", "hasta",
    "y", "o", "pero", "sino", "aunque", "porque", "ya", "que", "como", "cuando", "donde",
    "mayor", "menor", "mejor", "peor", "principal", "gran", "grande",
    "nuevo", "nueva", "primer", "primera", "segundo", "segunda", "tercer", "tercera",
    "este", "esta", "estos", "estas", "todo", "toda", "todos", "todas", "cada",
    "más", "mas", "menos", "muy", "tan", "tanto", "así", "asi", "bien", "mal",
    # English common verbs
    "is", "are", "was", "were", "has", "have", "had", "includes", "including",
    "provides", "providing", "allows", "allowing", "requires", "requiring",
    "represents", "consists", "starts", "finishes", "uses", "using", "should",
    "can", "could", "will", "would", "must", "ensures", "ensure", "edits", "edit",
    "writes", "write", "reads", "read", "inspects", "inspect", "verifies", "verify",
    "checks", "check", "evaluates", "evaluate", "adds", "add", "creates", "create",
    "updates", "update", "deletes", "delete", "runs", "run", "scans", "scan",
    "built", "build", "designed", "implemented", "defined", "adopted", "achieved",
    "serves", "combines", "generates", "delivers", "maintains",
    # English prepositions, articles, adjectives, adverbs & conjunctions
    "the", "a", "an", "at", "in", "on", "of", "for", "with", "by", "from",
    "about", "under", "over", "into", "through", "during", "before", "after",
    "and", "or", "but", "so", "yet", "because", "although", "while", "since",
    "greater", "lesser", "major", "minor", "main", "primary", "secondary",
    "new", "high", "low", "first", "second", "third", "each", "every", "all",
    "this", "that", "these", "those", "how", "when", "where", "why", "which",
    "more", "less", "most", "least", "well", "very", "also",
})


def normalize_bullet_colons(content: str) -> str:
    """Normalize bullet point colons: place colon outside bold tags and lowercase
    the first token core after the colon unless an exemption applies (C-37),
    preserving proper nouns, acronyms, and code formatting."""
    lines = content.split("\n")
    in_fence = False
    fence_char: str | None = None
    res: list[str] = []

    for line in lines:
        stripped = line.lstrip()
        if not in_fence:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                fence_char = stripped[:3]
                in_fence = True
                res.append(line)
                continue

            m = _BULLET_COLON_RE.match(line)
            if m and (m.group(3) == ":" or m.group(2).rstrip().endswith(":")):
                prefix = m.group(1)
                label = m.group(2).strip().rstrip(":")
                rest = _lowercase_bullet_colon_core(m.group(4))
                res.append(f"{prefix}**{label}**: {rest}")
            else:
                res.append(line)
        else:
            if fence_char and stripped.startswith(fence_char):
                fence_char = None
                in_fence = False
            res.append(line)

    return "\n".join(res)


def get_schema_documentation(
    target_type: str | None = None, schema: ActiveSchema | None = None
) -> str:
    """Generate schema documentation and templates directly from active schema."""
    active = schema or load_active_schema()
    # Schema introspection scoping (SPEC-202612 Q-1/AC-13): the `handoff`
    # type stays registered in `active.types` for v3 dual-read validation,
    # but on schema_version >= 4 wikis it is absent from introspection
    # (full listing and `--type handoff`, which then mirrors unknown types).
    if active.schema_version >= 4:
        active_types = {t: cfg for t, cfg in active.types.items() if t != "handoff"}
    else:
        active_types = active.types
    types_to_show = [target_type] if target_type and target_type in active_types else sorted(active_types.keys())

    if target_type and target_type not in active_types:
        return f"Unknown type '{target_type}'. Valid types for profile '{active.profile}': {', '.join(sorted(active_types.keys()))}"

    lines = [f"# Brain-79 Frontmatter Schema Reference (Profile: {active.profile})", ""]
    for t in types_to_show:
        cfg = active_types[t]
        lines.append(f"## Type: `{t}`")
        lines.append(f"- **Required fields**: {', '.join(cfg['required']) if cfg['required'] else 'none'}")
        lines.append(f"- **Optional fields**: {', '.join(cfg['optional']) if cfg['optional'] else 'none'}")
        if cfg["enum"]:
            for field, vals in cfg["enum"].items():
                lines.append(f"- **Enum `{field}`**: {', '.join(vals)}")
        req_sec = cfg.get("required_sections", [])
        if req_sec:
            sec_display = [s if isinstance(s, str) else " / ".join(s) for s in req_sec]
            lines.append(f"- **Required sections**: {', '.join(sec_display)}")
        lines.append("\nTemplate:")
        lines.append("```yaml")
        lines.append(generate_frontmatter_template(t, schema=active))
        lines.append("```")
        lines.append("\nDocument Skeleton:")
        lines.append("```markdown")
        lines.append(generate_document_skeleton(t, schema=active))
        lines.append("```\n")

    return "\n".join(lines).rstrip()


def _normalize_content(content: str) -> str:
    """Strip BOM and normalize line endings to LF."""
    if content.startswith("\ufeff"):
        content = content[1:]
    return content.replace("\r\n", "\n").replace("\r", "\n")


def _clean_value(val: str) -> str:
    val = val.strip()
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        val = val[1:-1]
    return val.strip()


def _parse_inline_list(val_str: str) -> list[str]:
    reader = csv.reader([val_str], skipinitialspace=True)
    items = next(reader, [])
    return [_clean_value(i) for i in items if i.strip()]


_PARSE_CACHE_MAX = 2048
_PARSE_CACHE: dict[str, tuple[dict[str, Any], str]] = {}


def _clone_yaml_value(val: Any, _memo: dict[int, Any] | None = None) -> Any:
    """Lightweight cycle-safe recursive cloner for primitive YAML structures."""
    if val is None or isinstance(val, (str, int, float, bool, date, datetime)):
        return val
    obj_id = id(val)
    if _memo is not None and obj_id in _memo:
        return _memo[obj_id]
    if isinstance(val, dict):
        if _memo is None:
            _memo = {}
        out_dict: dict[Any, Any] = {}
        _memo[obj_id] = out_dict
        for k, v in val.items():
            out_dict[k] = _clone_yaml_value(v, _memo)
        return out_dict
    if isinstance(val, list):
        if _memo is None:
            _memo = {}
        out_list: list[Any] = []
        _memo[obj_id] = out_list
        for item in val:
            out_list.append(_clone_yaml_value(item, _memo))
        return out_list
    return copy.deepcopy(val)


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse line-based frontmatter from markdown content.

    Supports:
        - `key: value` (simple string)
        - `key:` (empty value)
        - `key: [item1, item2]` (inline list)
        - `key:\n  - item1\n  - item2` (multi-line list)

    Returns:
        (metadata_dict, body_without_frontmatter)

    Raises:
        FrontmatterError if frontmatter is missing or malformed.
    """
    if content in _PARSE_CACHE:
        cached_meta, cached_body = _PARSE_CACHE[content]
        return _clone_yaml_value(cached_meta), cached_body

    content = _normalize_content(content)
    if not content.startswith("---\n") and content != "---":
        raise FrontmatterError(
            "Article lacks frontmatter. Every article (except INDEX.md, SCHEMA.md) "
            "MUST start with YAML frontmatter between `---` delimiters."
        )

    lines = content.split("\n")
    end_idx = next(
        (i for i in range(1, len(lines)) if lines[i] == "---"),
        None,
    )
    if end_idx is None:
        raise FrontmatterError(
            f"Frontmatter opened at line 1 but no closing `---` found "
            f"(searched {len(lines)} lines)."
        )

    # Parse YAML mapping while keeping dates as ISO strings
    raw_yaml_block = "\n".join(lines[1:end_idx])
    metadata: dict[str, Any] = {}
    try:
        parsed = yaml.load(raw_yaml_block, Loader=_UniqueKeySafeLoader)
        if isinstance(parsed, dict):
            # Normalize dates/numbers to strings where expected (e.g. date objects to YYYY-MM-DD)
            norm: dict[str, Any] = {}
            for k, v in parsed.items():
                if not isinstance(k, str):
                    raise FrontmatterError(f"Frontmatter keys must be strings, got {type(k).__name__}: {k!r}")
                if isinstance(v, (date, datetime)):
                    norm[k] = v.isoformat()
                else:
                    norm[k] = v
            metadata = norm
        elif parsed is not None:
            raise FrontmatterError("Frontmatter malformed: must be a YAML mapping (key-value dictionary).")
    except Exception as e:
        if isinstance(e, FrontmatterError):
            raise
        raise FrontmatterError(f"Frontmatter malformed YAML: {e}")

    body = "\n".join(lines[end_idx + 1:]).lstrip("\n")
    if len(_PARSE_CACHE) >= _PARSE_CACHE_MAX:
        _PARSE_CACHE.pop(next(iter(_PARSE_CACHE)))
    _PARSE_CACHE[content] = (_clone_yaml_value(metadata), body)
    return metadata, body


def _has_non_empty_applies_to_value(applies: Any) -> bool:
    """Return True iff an applies_to value declares at least one pattern."""
    if applies is None:
        return False
    if isinstance(applies, str):
        stripped = applies.strip()
        return bool(stripped) and stripped.lower() not in ("none", "null")
    if isinstance(applies, list):
        return any(
            isinstance(item, str)
            and bool(item.strip())
            and item.strip().lower() not in ("none", "null")
            for item in applies
        )
    return bool(applies)


def validate_frontmatter(
    meta: dict[str, Any],
    path: str,
    schema: ActiveSchema | None = None,
    advisories: list[dict[str, Any]] | None = None,
) -> None:
    """Validate that frontmatter metadata conforms to the schema for the given path.

    Collects all violations across fields, enums, dates, and unknown keys in a single pass.
    """
    issues: list[dict[str, str]] = []
    active = schema or load_active_schema()
    active_types = active.types

    declared_type = meta.get("type")
    if not declared_type:
        issues.append({
            "rule": "frontmatter_missing_type",
            "message": "Frontmatter lacks `type` field.",
            "actionable": f"Add `type: <one of: {', '.join(sorted(active_types.keys()))}>` to frontmatter.",
        })
    elif declared_type not in active_types:
        issues.append({
            "rule": "frontmatter_invalid_type",
            "message": f"Unknown frontmatter type '{declared_type}'.",
            "actionable": f"Use one of: {sorted(active_types.keys())}",
        })

    if declared_type and declared_type in active_types:
        type_cfg = active_types[declared_type]

        # Required fields check
        for field in type_cfg["required"]:
            if field not in meta:
                issues.append({
                    "rule": "frontmatter_missing_field",
                    "message": f"Frontmatter for type='{declared_type}' lacks required field `{field}`.",
                    "actionable": f"Add `{field}: <value>` to frontmatter.",
                })

        # Enum checks
        for field, allowed_values in type_cfg["enum"].items():
            val = meta.get(field)
            if val is not None and val not in allowed_values:
                issues.append({
                    "rule": "frontmatter_invalid_enum",
                    "message": f"Field `{field}` has value '{val}' but must be one of: {allowed_values}.",
                    "actionable": f"Change `{field}` to one of: {allowed_values}",
                })

        # Decisions must not govern targets via applies_to (C-11)
        if declared_type == "decision" and _has_non_empty_applies_to_value(meta.get("applies_to")):
            issues.append({
                "rule": "decision_applies_to_forbidden",
                "message": "`type: decision` articles must not declare `applies_to`; record related articles in `related` instead.",
                "actionable": "Remove `applies_to` from the decision frontmatter (run `brain79 migrate --apply` or edit `related`).",
            })

        # Date check for last_updated
        last_updated = meta.get("last_updated")
        if last_updated:
            try:
                date.fromisoformat(str(last_updated))
            except ValueError:
                issues.append({
                    "rule": "frontmatter_invalid_date",
                    "message": f"`last_updated` must be ISO date (YYYY-MM-DD), got '{last_updated}'.",
                    "actionable": "Use format YYYY-MM-DD.",
                })

        # Date check for date field if applicable
        if "date" in type_cfg["required"] or "date" in meta:
            d_val = str(meta.get("date", ""))
            if d_val:
                try:
                    date.fromisoformat(d_val)
                except ValueError:
                    issues.append({
                        "rule": "frontmatter_invalid_date",
                        "message": f"`date` must be ISO date (YYYY-MM-DD), got '{d_val}'.",
                        "actionable": "Use format YYYY-MM-DD.",
                    })

        # Unknown keys check
        for key in meta:
            if (
                key not in type_cfg["required"]
                and key not in type_cfg["optional"]
                and key not in ALLOWED_UNKNOWN_KEYS
                and not _X_EXTENSION_KEY_RE.fullmatch(str(key))
            ):
                unknown_entry = {
                    "rule": "frontmatter_unknown_key",
                    "message": f"Unknown frontmatter key '{key}' for type='{declared_type}'.",
                    "actionable": f"Remove `{key}`, prefix with `x_`, or add it to ALLOWED_UNKNOWN_KEYS if intentional.",
                }
                if active.schema_version > CURRENT_SCHEMA_VERSION or active.unknown_key_policy == "warn":
                    if advisories is not None:
                        advisories.append(unknown_entry)
                else:
                    issues.append(unknown_entry)

        # applies_to_digest check
        if "applies_to_digest" in meta:
            digest_val = meta["applies_to_digest"]
            if not isinstance(digest_val, str) or not re.fullmatch(r"^sha256:[0-9a-f]{16}$", str(digest_val)):
                issues.append({
                    "rule": "frontmatter_invalid_digest",
                    "message": f"`applies_to_digest` must match '^sha256:[0-9a-f]{{16}}$', got '{digest_val}'.",
                    "actionable": "Ensure `applies_to_digest` has prefix 'sha256:' followed by 16 hex characters.",
                })

        # applies_to_count check
        if "applies_to_count" in meta:
            cnt = meta["applies_to_count"]
            if not isinstance(cnt, int) or isinstance(cnt, bool) or cnt < 0:
                issues.append({
                    "rule": "frontmatter_invalid_count",
                    "message": f"`applies_to_count` must be a non-negative integer, got '{cnt}'.",
                    "actionable": "Ensure `applies_to_count` is an integer >= 0.",
                })

    if issues:
        target_t = declared_type if declared_type in active_types else infer_type_for_path(path, schema=active)
        if len(issues) == 1:
            raise ValidationError(
                rule=issues[0]["rule"],
                path=path,
                message=issues[0]["message"],
                actionable=issues[0]["actionable"],
                issues=issues,
                target_type=target_t,
            )
        else:
            msg_lines = "\n".join(f"- {i['message']}" for i in issues)
            act_lines = "\n".join(f"- {i['rule']}: {i['actionable']}" for i in issues)
            raise ValidationError(
                rule=issues[0]["rule"],
                path=path,
                message=f"Frontmatter validation failed for '{path}' with {len(issues)} violations:\n{msg_lines}",
                actionable=act_lines,
                issues=issues,
                target_type=target_t,
            )


def validate_location_consistency(
    meta: dict[str, Any], path: str, schema: ActiveSchema | None = None
) -> None:
    """Validate that declared type matches expected location.

    Caller MUST pass a relative path that has been resolved against wiki_root.
    Path traversal prevention is handled upstream by _safe_resolve in wiki.py.
    """
    declared_type = meta.get("type")
    if not declared_type:
        return

    from brain79.core.navigation import is_index_path

    active = schema or load_active_schema()
    clean_path = path.replace("\\", "/").strip()
    rel = Path(clean_path)
    rel_posix_str = rel.as_posix()
    expected_type = "navigation" if is_index_path(rel_posix_str) else None
    if expected_type is None:
        for location_prefix, expected in active.location_to_type.items():
            if rel_posix_str == location_prefix or rel_posix_str.startswith(location_prefix + "/"):
                expected_type = expected
                break

    if expected_type is None:
        raise ValidationError(
            rule="location_unknown",
            path=path,
            message=f"Cannot determine expected type for location '{rel.parts[0] if len(rel.parts) > 1 else rel.name}'.",
            actionable="Move file to a known directory or add the location to SCHEMA.md.",
        )

    if declared_type != expected_type:
        raise ValidationError(
            rule="type_location_mismatch",
            path=path,
            message=f"type='{declared_type}' but file is in '{rel.parts[0] if len(rel.parts) > 1 else '.'}' (expected type='{expected_type}').",
            actionable=f"Move file to a directory matching type='{declared_type}', or change frontmatter type to '{expected_type}'.",
        )

    if declared_type == "changelog":
        stem = rel.stem
        if "." in stem or re.match(r"^\d", stem):
            raise ValidationError(
                rule="invalid_changelog_slug",
                path=path,
                message=f"Changelog slug '{rel.name}' violates standard naming convention.",
                actionable="Use kebab-case semver slug format 'vX-Y-Z.md' (e.g. 'v1-1-0.md' instead of '1.1.0.md').",
            )
