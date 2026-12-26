"""SPEC-202612-remove-handoff-feature — S1 interface removal tests.

Covers AC-1 (orient), AC-2 (session_commit surface), AC-3 (CLI whitelist/help),
AC-12 (commit rejections unchanged), AC-15 (orient budget/ranking),
AC-16 (MCP schema), AC-17 (empty-session error text). Later stages append
their tests to this file.
"""

import inspect
import json
from typing import Any
from collections.abc import Generator
from pathlib import Path

import pytest

from brain79.__main__ import ROOT_HELP, main
from brain79.cli.dispatch import WHITELIST
from brain79.config import set_project_root
from brain79.core.frontmatter import ValidationError, clear_schema_cache
from brain79.core.init_project import init_project
from brain79.core.session_commit import commit_session
from conftest import strip_seeded_foundational_articles

_HANDOFF_PAYLOAD: dict[str, object] = {
    "session_type": "feature",
    "summary": "Attempt handoff",
    "completed_work": ["Nothing"],
    "pending_work": [],
    "boot_instruction": "No pending tasks.",
}

_INVALID_WRITE: dict[str, object] = {
    "path": "features/broken.md",
    "content": """---
type: feature
status: invalid_status_value
version: 1.0.0
---

# Broken Feature
""",
}


@pytest.fixture(autouse=True)
def clean_project(tmp_path: Path) -> Generator[Path, None, None]:
    """Fresh software-profile project (schema v4 wiki, born at S2) for surface tests."""
    set_project_root(tmp_path)
    clear_schema_cache()
    init_project(tmp_path, profile="software")
    strip_seeded_foundational_articles(tmp_path / ".brain-79")
    yield tmp_path
    set_project_root(None)
    clear_schema_cache()


def _wiki(project_root: Path) -> Path:
    return project_root / ".brain-79"


def _downgrade_schema_to_v3(wiki_root: Path, extra_meta: dict[str, object] | None = None) -> str:
    """Rewrite SCHEMA.md as a legacy v3 schema (scoped handoff layout + row)."""
    from brain79.core.frontmatter import dump_frontmatter, parse_frontmatter

    schema_path = wiki_root / "SCHEMA.md"
    meta, body = parse_frontmatter(schema_path.read_text(encoding="utf-8"))
    meta["schema_version"] = 3
    meta["handoff_layout"] = "scoped"
    if extra_meta:
        meta.update(extra_meta)
    if "`handoffs/`" not in body:
        body = body.replace(
            "| `INDEX.md` |",
            "| `handoffs/` | `handoff` | `type`, `session_type`, `previous_ref`, `last_updated` | — | Legacy handoffs |\n| `INDEX.md` |",
            1,
        )
    text = dump_frontmatter(meta, body)
    schema_path.write_text(text, encoding="utf-8", newline="\n")
    clear_schema_cache()
    return text


def _raw_session_count(project_root: Path) -> int:
    return len(list((_wiki(project_root) / "_raw" / "sessions").glob("*.md")))


def test_orient_has_no_handoff_section_on_legacy_wiki(clean_project: Path) -> None:
    """AC-1/C-1: orient surfaces no handoff section/body/pointer on a legacy v3 wiki.

    The Active Schema Summary legacy `handoffs/` managed-directory row stays
    until S3 migration (C-1 explicit).
    """
    from brain79.core.orient import orient

    wiki_root = _wiki(clean_project)
    # C-1: the legacy managed-directory row prints on an unmigrated v3 wiki
    # until C-6 migration; fresh wikis are now born at v4 (S2), so downgrade.
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "stale-foreign.md").write_text(
        "---\n"
        "type: handoff\n"
        "summary: Foreign stale handoff\n"
        "session_type: feature\n"
        "previous_ref: none\n"
        "last_updated: 2026-01-01\n"
        "---\n\n"
        "# Stale\n\nFOREIGN-STALE-HANDOFF-TOKEN-9f3 boot instruction.\n",
        encoding="utf-8",
    )

    out = orient(task="any task", wiki_root=wiki_root)

    assert "Active handoff state" not in out
    assert "FOREIGN-STALE-HANDOFF-TOKEN-9f3" not in out
    assert "stale-foreign" not in out
    assert "`handoffs/`" in out


def test_session_commit_rejects_handoff_argument(
    clean_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC-2/C-2: a top-level `handoff` key fails pre-write (core + MCP + CLI exit 2)."""
    from brain79.server import brain79_session_commit

    assert _raw_session_count(clean_project) == 0

    # Core: handoff-only payload is rejected naming `handoff`, before any write.
    with pytest.raises(ValueError, match="handoff"):
        commit_session({"handoff": dict(_HANDOFF_PAYLOAD)})

    # Core: handoff key alongside a write still rejects pre-write.
    with pytest.raises(ValueError, match="handoff"):
        commit_session(
            {
                "handoff": dict(_HANDOFF_PAYLOAD),
                "writes": [dict(_INVALID_WRITE)],
            }
        )
    assert not (_wiki(clean_project) / "features" / "broken.md").exists()
    assert _raw_session_count(clean_project) == 0

    # MCP: args dict carrying `handoff` returns an error naming it, no success receipt.
    mcp_result = brain79_session_commit(args={"handoff": dict(_HANDOFF_PAYLOAD)})
    assert "handoff" in mcp_result.lower()
    assert "Transaction Committed Successfully" not in mcp_result
    assert _raw_session_count(clean_project) == 0

    # CLI: payload file with a `handoff` key exits 2 and writes nothing.
    payload_file = clean_project / "payload.json"
    payload_file.write_text(
        json.dumps(
            {
                "handoff": _HANDOFF_PAYLOAD,
                "session_summary": "cli handoff rejection check",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc_info:
        main(
            [
                "--project-root",
                str(clean_project),
                "session-commit",
                "--file",
                str(payload_file),
            ]
        )
    assert exc_info.value.code == 2
    assert "handoff" in capsys.readouterr().err.lower()
    assert _raw_session_count(clean_project) == 0

    # F-1 (fix-s1-c1): rejection is on key presence — an explicit JSON null
    # handoff value must fail identically at core, MCP, and CLI, pre-write.
    with pytest.raises(ValueError, match="handoff") as null_core:
        commit_session({"handoff": None, "session_summary": "null handoff check"})
    assert "empty" not in str(null_core.value).lower()
    assert _raw_session_count(clean_project) == 0

    # Precedence: a lone null handoff key yields the handoff error, not empty-session.
    with pytest.raises(ValueError, match="handoff") as null_only:
        commit_session({"handoff": None})
    assert "empty" not in str(null_only.value).lower()

    mcp_null = brain79_session_commit(args={"handoff": None})
    assert "'handoff'" in mcp_null
    assert "Transaction Committed Successfully" not in mcp_null
    assert _raw_session_count(clean_project) == 0

    null_payload_file = clean_project / "payload_null.json"
    null_payload_file.write_text(
        json.dumps({"handoff": None, "session_summary": "cli null handoff check"}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as null_cli:
        main(
            [
                "--project-root",
                str(clean_project),
                "session-commit",
                "--file",
                str(null_payload_file),
            ]
        )
    assert null_cli.value.code == 2
    assert "handoff" in capsys.readouterr().err.lower()
    assert _raw_session_count(clean_project) == 0


def test_handoff_subcommands_exit_2(clean_project: Path) -> None:
    """AC-3/C-3: handoff subcommands are absent from whitelist/help and exit 2."""
    for name in ("handoff-write", "handoff-read", "handoff-purge"):
        assert name not in WHITELIST
        assert name not in ROOT_HELP
        with pytest.raises(SystemExit) as exc_info:
            main(["--project-root", str(clean_project), name])
        assert exc_info.value.code == 2
        with pytest.raises(SystemExit) as help_exc:
            main(["--help", name])
        assert help_exc.value.code == 2


def test_commit_rejections_unchanged(clean_project: Path) -> None:
    """AC-12/C-12: pre-removal validation rejections fire unchanged minus handoff.

    An invalid-frontmatter write still raises ValidationError with no file
    written; adding a `handoff` key rejects on that key first (pre-write).
    """
    payload: dict[str, object] = {
        "session_summary": "Attempt with broken article",
        "writes": [dict(_INVALID_WRITE)],
    }
    with pytest.raises(ValidationError):
        commit_session(payload)
    assert not (_wiki(clean_project) / "features" / "broken.md").exists()
    assert _raw_session_count(clean_project) == 0

    payload_with_handoff = dict(payload)
    payload_with_handoff["handoff"] = dict(_HANDOFF_PAYLOAD)
    with pytest.raises(ValueError, match="handoff"):
        commit_session(payload_with_handoff)
    assert not (_wiki(clean_project) / "features" / "broken.md").exists()
    assert _raw_session_count(clean_project) == 0


def test_orient_budget_unchanged(clean_project: Path) -> None:
    """AC-15/C-12: the 64,000-char orient inline cap and 3-signal ranking are unchanged."""
    from brain79.core.context import rank_context_articles
    from brain79.core.orient import MAX_ORIENT_INLINE_CHARS, orient

    assert MAX_ORIENT_INLINE_CHARS == 64_000

    wiki_root = _wiki(clean_project)
    (wiki_root / "features" / "auth.md").write_text(
        """---
type: feature
summary: Authentication service with JWT tokens
status: shipped
version: 1.0.0
last_updated: 2026-11-02
applies_to:
  - "src/auth/*.py"
---

# Authentication

JWT login handling.
""",
        encoding="utf-8",
    )
    (wiki_root / "features" / "billing.md").write_text(
        """---
type: feature
summary: Billing and invoicing records
status: shipped
version: 1.0.0
last_updated: 2026-11-02
applies_to:
  - "src/billing/*.py"
---

# Billing

Invoice records.
""",
        encoding="utf-8",
    )

    ranked = rank_context_articles(
        task="authentication login",
        paths=["src/auth/jwt.py"],
        wiki_root=wiki_root,
    )
    assert ranked, "ranker returned no articles"
    assert ranked[0][1].name == "auth.md"

    # F-2 (fix-s1-c1): over-cap orient fixture — two ~41k-char ranked articles
    # cannot both inline under the 64,000-char budget; the top-ranked article
    # inlines fully (tail token present) and the next degrades (tail absent),
    # with ranking order preserved in the output.
    filler_a = "authentication login budget pressure alpha. " * 900
    filler_b = "authentication login budget pressure beta. " * 900
    (wiki_root / "features" / "overcap-a.md").write_text(
        "---\n"
        "type: feature\n"
        "summary: Authentication login alpha overcap fixture\n"
        "status: shipped\n"
        "version: 1.0.0\n"
        "last_updated: 2026-11-02\n"
        "applies_to:\n"
        '  - "src/auth/*.py"\n'
        "---\n\n"
        "# Authentication Login Alpha\n\n"
        f"{filler_a}\n\nOVERCAP-A-TAIL-TOKEN\n",
        encoding="utf-8",
    )
    (wiki_root / "features" / "overcap-b.md").write_text(
        "---\n"
        "type: feature\n"
        "summary: Authentication login beta overcap fixture\n"
        "status: shipped\n"
        "version: 1.0.0\n"
        "last_updated: 2026-11-02\n"
        "applies_to:\n"
        '  - "src/auth/*.py"\n'
        "---\n\n"
        "# Authentication Login Beta\n\n"
        f"{filler_b}\n\nOVERCAP-B-TAIL-TOKEN\n",
        encoding="utf-8",
    )

    out = orient(
        task="authentication login",
        paths=["src/auth/jwt.py"],
        max_articles=4,
        wiki_root=wiki_root,
    )
    assert "OVERCAP-A-TAIL-TOKEN" in out
    assert "OVERCAP-B-TAIL-TOKEN" not in out
    assert out.index("OVERCAP-A-TAIL-TOKEN") < out.index("overcap-b.md")
    assert len(out) < MAX_ORIENT_INLINE_CHARS + 16_384


@pytest.mark.asyncio
async def test_mcp_schema_has_no_handoff_parameter() -> None:
    """AC-16/C-2: the MCP session_commit schema declares no `handoff` parameter."""
    from brain79.server import brain79_session_commit, create_mcp_server

    assert "handoff" not in inspect.signature(brain79_session_commit).parameters

    server = create_mcp_server()
    try:
        tools = await server.list_tools()
        tool = next(t for t in tools if t.name == "brain79_session_commit")
        schema = tool.parameters
        assert isinstance(schema, dict)
        properties = schema.get("properties", {})
        assert "handoff" not in properties
    finally:
        close = getattr(server, "close", None)
        if callable(close):
            res = close()
            if inspect.isawaitable(res):
                await res


def test_empty_session_error_omits_handoff(clean_project: Path) -> None:
    """AC-17/C-2: the empty-session error text does not mention handoff."""
    with pytest.raises(ValueError) as exc_info:
        commit_session({})
    assert "handoff" not in str(exc_info.value).lower()
    assert "empty session" in str(exc_info.value).lower()


def test_init_creates_no_handoffs_dir(clean_project: Path, tmp_path: Path) -> None:
    """AC-4/C-4: fresh init/bootstrap wikis are born at v4 with no handoffs/ dir."""
    from brain79.core.frontmatter import parse_frontmatter

    wiki_root = _wiki(clean_project)
    assert not (wiki_root / "handoffs").exists()
    meta, _ = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    assert meta["schema_version"] == 4
    assert "handoff_layout" not in meta

    # General profile and non-strict enforcement (init fallback literal path).
    for name, profile, enforcement in [
        ("general-proj", "general", "strict"),
        ("balanced-proj", "software", "balanced"),
    ]:
        proj = tmp_path / name
        proj.mkdir()
        init_project(proj, profile=profile, enforcement=enforcement, auto_git_init=False)
        clear_schema_cache()
        sub_wiki = proj / ".brain-79"
        assert not (sub_wiki / "handoffs").exists(), name
        sub_meta, _ = parse_frontmatter((sub_wiki / "SCHEMA.md").read_text(encoding="utf-8"))
        assert sub_meta["schema_version"] == 4, name
        assert "handoff_layout" not in sub_meta, name
        assert sub_meta["enforcement"] == enforcement, name

    # Bootstrap seam: run_bootstrap creates no directories (tree comes from
    # init); a bootstrap run on the v4 wiki must not create handoffs/.
    clear_schema_cache()
    from brain79.core.bootstrap import run_bootstrap

    manifest = run_bootstrap(force=True)
    assert manifest
    assert not (wiki_root / "handoffs").exists()

    # F-4 (fix-s2-c1): a fresh v4 wiki shows no handoffs row in the orient
    # Active Schema Summary (the legacy row is v3-only, per C-1).
    from brain79.core.orient import orient

    orient_out = orient(task="fresh v4 probe", wiki_root=wiki_root)
    assert "`handoffs/`" not in orient_out

    # F-5 (fix-s2-c1): a v4 wiki rejects commit writes under handoffs/
    # (unknown location) and does not recreate the directory.
    with pytest.raises(ValidationError, match="handoffs"):
        commit_session(
            {
                "writes": [
                    {
                        "path": "handoffs/probe.md",
                        "content": (
                            "---\n"
                            "type: handoff\n"
                            "summary: Probe handoff write\n"
                            "session_type: feature\n"
                            "previous_ref: none\n"
                            "last_updated: 2026-12-18\n"
                            "---\n\n"
                            "# Probe\n\n## Overview\n\nProbe body.\n"
                        ),
                    }
                ]
            }
        )
    assert not (wiki_root / "handoffs").exists()


def test_templates_schema_v4_no_handoff(
    clean_project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC-13/C-4: templates, version constant, gitattributes carry no handoff."""
    from importlib import resources

    from brain79.core.frontmatter import CURRENT_SCHEMA_VERSION, parse_frontmatter
    from brain79.core.init_project import GITATTRIBUTES_RULES

    assert CURRENT_SCHEMA_VERSION == 4
    for template_name in ("SCHEMA.md", "SCHEMA_GENERAL.md"):
        text = (resources.files("brain79.templates") / template_name).read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(text)
        assert meta["schema_version"] == 4, template_name
        assert "handoff_layout" not in meta, template_name
        assert "handoff_layout" not in text.lower(), template_name
        assert "`handoffs/`" not in text, template_name
        assert "handoff" not in text.lower(), template_name
    assert "handoffs/** !merge" not in GITATTRIBUTES_RULES
    assert not any(rule.startswith("handoffs") for rule in GITATTRIBUTES_RULES)
    ga_text = (_wiki(clean_project) / ".gitattributes").read_text(encoding="utf-8")
    assert "handoffs" not in ga_text

    # AC-13/Q-1: schema introspection omits the handoff type on a v4 wiki.
    with pytest.raises(SystemExit) as v4_all:
        main(["--project-root", str(clean_project), "schema"])
    assert v4_all.value.code == 0
    v4_out = capsys.readouterr().out
    assert "## Type: `handoff`" not in v4_out
    assert "type: handoff" not in v4_out
    assert "# Handoff Title" not in v4_out
    assert "## Type: `feature`" in v4_out

    # `--type handoff` on v4 behaves exactly like any unknown type
    # (same exit code and message shape, valid-types list included).
    with pytest.raises(SystemExit) as v4_unknown:
        main(["--project-root", str(clean_project), "schema", "--type", "unknown_type_xyz"])
    assert v4_unknown.value.code == 0
    unknown_out = capsys.readouterr().out
    assert unknown_out.startswith("Unknown type 'unknown_type_xyz'.")

    with pytest.raises(SystemExit) as v4_handoff:
        main(["--project-root", str(clean_project), "schema", "--type", "handoff"])
    assert v4_handoff.value.code == v4_unknown.value.code
    handoff_out = capsys.readouterr().out
    assert handoff_out == unknown_out.replace("unknown_type_xyz", "handoff")
    assert "## Type: `handoff`" not in handoff_out

    # AC-13/Q-1 dual-read: on a v3 wiki introspection is unchanged.
    _downgrade_schema_to_v3(_wiki(clean_project))
    with pytest.raises(SystemExit) as v3_all:
        main(["--project-root", str(clean_project), "schema"])
    assert v3_all.value.code == 0
    v3_out = capsys.readouterr().out
    assert "## Type: `handoff`" in v3_out
    assert "type: handoff" in v3_out
    assert "# Handoff Title" in v3_out

    with pytest.raises(SystemExit) as v3_handoff:
        main(["--project-root", str(clean_project), "schema", "--type", "handoff"])
    assert v3_handoff.value.code == 0
    v3_handoff_out = capsys.readouterr().out
    assert "## Type: `handoff`" in v3_handoff_out
    assert "type: handoff" in v3_handoff_out
    assert "# Handoff Title" in v3_handoff_out


def test_schema_writers_never_readd_handoff_layout(clean_project: Path) -> None:
    """AC-20/C-4: SCHEMA writers never re-add handoff_layout or the row.

    `sync_schema_file` is the single writer seam behind init-adjacent
    update-project, doctor --fix, and migration (migration.py calls it);
    this test pins its written SCHEMA text: (a) no `handoff_layout` key,
    (b) no `handoff` managed-directory row, (c) other keys and x_*
    extensions preserved.
    """
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.init_project import sync_schema_file

    wiki_root = _wiki(clean_project)
    v3_text = _downgrade_schema_to_v3(wiki_root, {"x_custom_probe": "keep-me"})
    assert "handoff_layout" in v3_text
    schema_path = wiki_root / "SCHEMA.md"
    schema_path.write_text(
        v3_text + "\n## Project-specific schema extensions\n\nCustom extension prose keep-me.\n",
        encoding="utf-8",
        newline="\n",
    )
    clear_schema_cache()

    changed, _msg = sync_schema_file(wiki_root)
    assert changed
    written = schema_path.read_text(encoding="utf-8")
    meta, _body = parse_frontmatter(written)
    # (a) no handoff_layout key in frontmatter or text
    assert meta["schema_version"] == 4
    assert "handoff_layout" not in meta
    assert "handoff_layout" not in written
    # (b) no handoff managed-directory row in the written SCHEMA
    assert "`handoffs/`" not in written
    assert "handoff" not in written.lower()
    # (c) all other keys, x_* extensions, and custom body tail preserved
    assert meta["x_custom_probe"] == "keep-me"
    assert meta["index_layout"] == "hierarchical"
    assert meta["unknown_key_policy"] == "strict"
    assert meta["profile"] == "software"
    assert "Custom extension prose keep-me." in written

    clear_schema_cache()
    changed_again, _ = sync_schema_file(wiki_root)
    assert not changed_again
    written_again = schema_path.read_text(encoding="utf-8")
    assert "handoff_layout" not in written_again
    assert "`handoffs/`" not in written_again


def test_v3_wiki_dual_read(clean_project: Path) -> None:
    """AC-5/C-5: legacy v3 wiki readers complete; no handoffs/ type-location errors."""
    from brain79.core.ci_check import run_ci_check
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.lint import collect_wiki_lint_results
    from brain79.core.orient import orient

    wiki_root = _wiki(clean_project)
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    legacy_text = (
        "---\n"
        "type: handoff\n"
        "summary: Legacy handoff fixture\n"
        "session_type: feature\n"
        "previous_ref: none\n"
        "last_updated: 2026-01-01\n"
        "---\n\n"
        "# Legacy Handoff\n\n## Overview\n\nLEGACY-HANDOFF-BODY-TOKEN boot.\n"
    )
    (handoffs_dir / "legacy.md").write_text(legacy_text, encoding="utf-8")
    # Deliberately mistyped legacy file: C-5 forbids type-location errors
    # for files under handoffs/ regardless of declared type.
    (handoffs_dir / "mistyped.md").write_text(
        "---\n"
        "type: topic\n"
        "summary: Mistyped legacy fixture\n"
        "status: active\n"
        "last_updated: 2026-01-01\n"
        "---\n\n"
        "# Mistyped\n\n## Overview\n\nMistyped legacy body.\n",
        encoding="utf-8",
    )

    # orient reader: completes, surfaces no legacy body, keeps the v3 row.
    out = orient(task="dual read probe", wiki_root=wiki_root)
    assert "LEGACY-HANDOFF-BODY-TOKEN" not in out
    assert "`handoffs/`" in out

    # lint reader: no type-location errors for handoffs/ files.
    result = collect_wiki_lint_results(wiki_root)
    bad = [
        issue
        for issue in result.org_issues
        if issue.rule == "type_location_mismatch" and issue.path.startswith("handoffs/")
    ]
    assert bad == []

    # session_commit reader: a normal valid write commits on the v3 wiki.
    (clean_project / "src").mkdir(exist_ok=True)
    (clean_project / "src" / "probe.py").write_text("x = 1\n", encoding="utf-8")
    commit_session(
        {
            "writes": [
                {
                    "path": "features/dual-read-probe.md",
                    "content": (
                        "---\n"
                        "type: feature\n"
                        "summary: Dual-read probe feature\n"
                        "status: shipped\n"
                        "version: 1.0.0\n"
                        "last_updated: 2026-12-18\n"
                        "applies_to:\n"
                        '  - "src/probe.py"\n'
                        "---\n\n"
                        "# Dual Read Probe\n\n## Overview\n\nProbe body.\n"
                    ),
                }
            ]
        }
    )
    assert (wiki_root / "features" / "dual-read-probe.md").exists()

    # ci-check reader: completes ok with no handoff-related issues (F-6).
    report = run_ci_check(project_root=clean_project, wiki_root=wiki_root)
    assert report.status == "ok"
    assert report.exit_code == 0
    assert not [
        issue
        for issue in report.issues
        if "handoff" in str(issue.get("rule", "")).lower()
        or "handoff" in str(issue.get("path", "")).lower()
        or "handoff" in str(issue.get("message", "")).lower()
    ]

    # Dual-read is read-only: legacy files and the v3 SCHEMA are untouched
    # (migration/deletion of legacy handoffs is S3, not S2).
    assert (handoffs_dir / "legacy.md").read_text(encoding="utf-8") == legacy_text
    assert (handoffs_dir / "mistyped.md").exists()
    meta, _ = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    assert meta["schema_version"] == 3


def _tree_snapshot_bytes(root: Path) -> dict[str, bytes]:
    """Map every regular, non-symlink file under `root` to its bytes (rel posix)."""
    return {
        entry.relative_to(root).as_posix(): entry.read_bytes()
        for entry in sorted(root.rglob("*"))
        if entry.is_file() and not entry.is_symlink()
    }


def _expected_v3_to_v4_schema_text(before: str) -> str:
    """Spec C-6 byte contract, independently restated: bump the version value,
    drop the `handoff_layout` frontmatter line and the `` `handoffs/` ``
    managed-directory table row, keep every other byte."""
    out: list[str] = []
    in_frontmatter = False
    seen_opening = False
    for line in before.splitlines(keepends=True):
        stripped = line.strip()
        if not seen_opening and stripped == "---":
            seen_opening = True
            in_frontmatter = True
            out.append(line)
            continue
        if in_frontmatter and stripped == "---":
            in_frontmatter = False
            out.append(line)
            continue
        if in_frontmatter:
            if line.startswith("handoff_layout:"):
                continue
            if line.startswith("schema_version:"):
                line = line.replace("schema_version: 3", "schema_version: 4", 1)
            out.append(line)
            continue
        if line.lstrip().startswith("|") and "`handoffs/`" in line:
            continue
        out.append(line)
    return "".join(out)


def test_migrate_v3_to_v4_preserves_bytes_idempotent(clean_project: Path) -> None:
    """AC-6/C-6: migrate copies legacy bytes to _raw/sessions with collision
    naming, rewrites SCHEMA to v4 preserving all other bytes, removes the
    tree only after copies succeed, and a second --apply is a no-op."""
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.migration import migrate_wiki

    wiki_root = _wiki(clean_project)
    v3_text = _downgrade_schema_to_v3(wiki_root, {"x_custom_probe": "keep-me"})
    schema_path = wiki_root / "SCHEMA.md"
    schema_path.write_text(
        v3_text + "\n## Project-specific schema extensions\n\nCustom extension prose keep-me.\n",
        encoding="utf-8",
        newline="\n",
    )
    clear_schema_cache()
    before_schema = schema_path.read_text(encoding="utf-8")

    handoffs_dir = wiki_root / "handoffs"
    (handoffs_dir / "nested" / "deep").mkdir(parents=True)
    sources: dict[str, bytes] = {
        ".gitkeep": b"",
        "aaa.md": b"---\ntype: handoff\nsummary: A\n---\n\nAAA-BYTES\n",
        "ccc.md": b"CCC-BYTES\n",
        "ddd.md": b"DDD-NEW-BYTES\n",
        "nested/.gitkeep": b"",
        "nested/bbb.md": b"BBB-BYTES\n",
        "nested/deep/bbb.md": b"BBB-DIFFERENT-BYTES\n",
        "rawnote": b"RAWNOTE-BYTES\n",
        "sub/rawnote": b"RAWNOTE-DIFFERENT-BYTES\n",
    }
    (handoffs_dir / "sub").mkdir(parents=True, exist_ok=True)
    for rel, data in sources.items():
        (handoffs_dir / rel).write_bytes(data)
    # Pre-existing destinations: identical bytes for ccc (one copy kept),
    # different bytes for ddd (forces -2).
    sessions_dir = wiki_root / "_raw" / "sessions"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    (sessions_dir / "ccc.md").write_bytes(sources["ccc.md"])
    (sessions_dir / "ddd.md").write_bytes(b"DDD-PREEXISTING-BYTES\n")
    # init seeds _raw/sessions/.gitkeep; remove it so "not copied" is observable.
    seeded_gitkeep = sessions_dir / ".gitkeep"
    if seeded_gitkeep.exists():
        seeded_gitkeep.unlink()

    migrate_wiki(wiki_root, dry_run=False)

    # SCHEMA: v4, no handoff key/row, byte-for-byte otherwise preserved.
    after_schema = schema_path.read_text(encoding="utf-8")
    meta, _ = parse_frontmatter(after_schema)
    assert meta["schema_version"] == 4
    assert "handoff_layout" not in meta
    assert "handoff_layout" not in after_schema
    assert "`handoffs/`" not in after_schema
    assert after_schema == _expected_v3_to_v4_schema_text(before_schema)

    # Tree removed only after copies; .gitkeep files never copied.
    assert not handoffs_dir.exists()
    assert not (sessions_dir / ".gitkeep").exists()
    # Verbatim preservation + collision naming.
    assert (sessions_dir / "aaa.md").read_bytes() == sources["aaa.md"]
    assert (sessions_dir / "bbb.md").read_bytes() == sources["nested/bbb.md"]
    assert (sessions_dir / "bbb-2.md").read_bytes() == sources["nested/deep/bbb.md"]
    assert (sessions_dir / "ccc.md").read_bytes() == sources["ccc.md"]
    assert not (sessions_dir / "ccc-2.md").exists()
    assert (sessions_dir / "ddd.md").read_bytes() == b"DDD-PREEXISTING-BYTES\n"
    assert (sessions_dir / "ddd-2.md").read_bytes() == sources["ddd.md"]
    assert (sessions_dir / "rawnote").read_bytes() == sources["rawnote"]
    assert (sessions_dir / "rawnote-2").read_bytes() == sources["sub/rawnote"]

    # Second --apply is a byte-identical no-op over the whole wiki tree.
    snapshot = _tree_snapshot_bytes(wiki_root)
    migrate_wiki(wiki_root, dry_run=False)
    assert _tree_snapshot_bytes(wiki_root) == snapshot


def test_migrate_dry_run_no_modifications(clean_project: Path) -> None:
    """AC-19/C-6: migrate dry-run lists the v3-to-v4 changes and modifies nothing."""
    from brain79.core.migration import migrate_wiki

    wiki_root = _wiki(clean_project)
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir = wiki_root / "handoffs"
    (handoffs_dir / "nested").mkdir(parents=True)
    (handoffs_dir / "one.md").write_bytes(b"ONE-BYTES\n")
    (handoffs_dir / "nested" / "one.md").write_bytes(b"ONE-DIFFERENT\n")
    (handoffs_dir / ".gitkeep").write_bytes(b"")
    clear_schema_cache()

    before = _tree_snapshot_bytes(wiki_root)
    report = migrate_wiki(wiki_root, dry_run=True)

    assert _tree_snapshot_bytes(wiki_root) == before
    assert handoffs_dir.exists()
    # F-14: assert the concrete planned-change line inside the Changes
    # section (not the always-present SCHEMA.md mention in Skipped).
    changes_section = report.split("## Changes", 1)[1].split("## Skipped", 1)[0]
    assert "SCHEMA.md: upgraded SCHEMA.md to schema_version 4" in changes_section
    assert "handoffs/one.md" in report
    assert "_raw/sessions/one.md" in report
    assert "_raw/sessions/one-2.md" in report


def test_migrate_copy_failure_then_rerun(
    clean_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC-18/C-6: a failed preservation copy aborts nonzero (CLI end-to-end)
    with SCHEMA byte-identical at v3 and `handoffs/` untouched, partial
    copies remaining; a rerun completes. Also pins: a symlink under
    `handoffs/` aborts nonzero untouched instead of being followed/skipped."""
    import shutil

    from brain79.core.frontmatter import parse_frontmatter

    wiki_root = _wiki(clean_project)
    _downgrade_schema_to_v3(wiki_root)
    schema_path = wiki_root / "SCHEMA.md"
    before_schema = schema_path.read_bytes()
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    payloads = {
        "01-first.md": b"FIRST-BYTES\n",
        "02-second.md": b"SECOND-BYTES\n",
        "03-third.md": b"THIRD-BYTES\n",
    }
    for name, data in payloads.items():
        (handoffs_dir / name).write_bytes(data)
    clear_schema_cache()

    real_copyfile = shutil.copyfile
    calls = {"count": 0}

    def flaky_copyfile(src: Any, dst: Any) -> Any:
        calls["count"] += 1
        if calls["count"] == 2:
            # F-11: simulate a failure partway through writing the copy.
            Path(dst).write_bytes(b"PARTIAL-TRUNCATED")
            raise OSError("injected mid-copy failure")
        return real_copyfile(src, dst)

    monkeypatch.setattr(shutil, "copyfile", flaky_copyfile)
    with pytest.raises(SystemExit) as exc_info:
        main(["--project-root", str(clean_project), "migrate", "--apply"])
    assert exc_info.value.code != 0
    # SCHEMA untouched at v3 (dispatch runs no sync before migrate_wiki;
    # copies run before any SCHEMA write inside migrate_wiki).
    assert schema_path.read_bytes() == before_schema
    meta, _ = parse_frontmatter(before_schema.decode("utf-8"))
    assert meta["schema_version"] == 3
    # handoffs/ untouched; the one completed copy remains.
    for name, data in payloads.items():
        assert (handoffs_dir / name).read_bytes() == data
    sessions_dir = wiki_root / "_raw" / "sessions"
    assert (sessions_dir / "01-first.md").read_bytes() == payloads["01-first.md"]
    assert not (sessions_dir / "02-second.md").exists()
    assert not (sessions_dir / "03-third.md").exists()
    # F-11: no partial/temp artifact remains at any destination name.
    assert [p.name for p in sessions_dir.iterdir() if "tmp" in p.name] == []

    # Rerun with the real copy completes the migration.
    monkeypatch.setattr(shutil, "copyfile", real_copyfile)
    with pytest.raises(SystemExit) as ok_info:
        main(["--project-root", str(clean_project), "migrate", "--apply"])
    assert ok_info.value.code == 0
    assert not handoffs_dir.exists()
    for name, data in payloads.items():
        assert (sessions_dir / name).read_bytes() == data
    meta, _ = parse_frontmatter(schema_path.read_text(encoding="utf-8"))
    assert meta["schema_version"] == 4

    # Non-regular pin: a symlink under handoffs/ aborts nonzero, untouched,
    # with no new preserved copies (planning validates before copying).
    clear_schema_cache()
    handoffs_dir.mkdir(parents=True)
    (handoffs_dir / "real.md").write_bytes(b"REAL-BYTES\n")
    (handoffs_dir / "link.md").symlink_to(handoffs_dir / "real.md")
    before_schema2 = schema_path.read_bytes()
    before_sessions = _tree_snapshot_bytes(sessions_dir)
    with pytest.raises(SystemExit) as link_info:
        main(["--project-root", str(clean_project), "migrate", "--apply"])
    assert link_info.value.code != 0
    assert (handoffs_dir / "link.md").is_symlink()
    assert (handoffs_dir / "real.md").read_bytes() == b"REAL-BYTES\n"
    assert schema_path.read_bytes() == before_schema2
    assert _tree_snapshot_bytes(sessions_dir) == before_sessions


def test_doctor_flags_legacy_handoffs(clean_project: Path) -> None:
    """AC-7/C-7: doctor emits exactly one warning naming the v3-to-v4
    migration on a legacy wiki (none on clean v4); doctor --fix migrates."""
    from brain79.core.doctor import DoctorCheck, DoctorReport, run_doctor
    from brain79.core.frontmatter import parse_frontmatter

    wiki_root = _wiki(clean_project)

    def migration_items(report: DoctorReport) -> list[DoctorCheck]:
        return [check for check in report.checks if check.category == "legacy_schema_migration"]

    # Clean v4 wiki: no warning item (the category reports ok).
    clean_report = run_doctor(project_root=clean_project, wiki_root=wiki_root)
    assert [c for c in migration_items(clean_report) if c.status == "warning"] == []

    # Legacy v3 wiki with files under handoffs/: exactly one warning.
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    legacy_bytes = b"LEGACY-DOCTOR-BYTES\n"
    (handoffs_dir / "legacy.md").write_bytes(legacy_bytes)
    clear_schema_cache()
    report = run_doctor(project_root=clean_project, wiki_root=wiki_root)
    # F-9/C-7: exactly one warning item in the whole report names the migration.
    assert len([c for c in report.checks if c.status == "warning"]) == 1
    items = migration_items(report)
    assert len(items) == 1
    item = items[0]
    assert item.status == "warning"
    combined = f"{item.message} {item.actionable or ''}".lower()
    assert "migrat" in combined
    assert "schema_version 4" in combined or "v3" in combined or "v4" in combined

    # doctor --fix applies the C-6 migration.
    fixed_report = run_doctor(project_root=clean_project, wiki_root=wiki_root, fix=True, force=True)
    assert fixed_report is not None
    clear_schema_cache()
    assert not handoffs_dir.exists()
    assert (wiki_root / "_raw" / "sessions" / "legacy.md").read_bytes() == legacy_bytes
    meta, _ = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    assert meta["schema_version"] == 4
    assert "handoff_layout" not in meta

    # v4 schema but files reappear under handoffs/: still exactly one warning.
    handoffs_dir.mkdir(parents=True)
    (handoffs_dir / "extra.md").write_bytes(b"EXTRA-BYTES\n")
    clear_schema_cache()
    report2 = run_doctor(project_root=clean_project, wiki_root=wiki_root)
    assert len(migration_items(report2)) == 1
    # F-9: the v4+handoffs fixture also carries exactly one warning total.
    assert len([c for c in report2.checks if c.status == "warning"]) == 1


def test_migrate_bom_v3_schema_rewritten(clean_project: Path) -> None:
    """F-7/C-6: a BOM-prefixed v3 SCHEMA is still rewritten to v4 (layout
    removed), the BOM byte is preserved, copies are made, tree removed."""
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.migration import migrate_wiki

    wiki_root = _wiki(clean_project)
    v3_text = _downgrade_schema_to_v3(wiki_root)
    schema_path = wiki_root / "SCHEMA.md"
    schema_path.write_bytes(b"\xef\xbb\xbf" + v3_text.encode("utf-8"))
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "x.md").write_bytes(b"BOM-LEGACY-BYTES\n")
    clear_schema_cache()

    migrate_wiki(wiki_root, dry_run=False)

    raw = schema_path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    meta, _ = parse_frontmatter(text)
    assert meta["schema_version"] == 4
    assert "handoff_layout" not in meta
    assert "handoff_layout" not in text
    assert not handoffs_dir.exists()
    assert (wiki_root / "_raw" / "sessions" / "x.md").read_bytes() == b"BOM-LEGACY-BYTES\n"


def test_migrate_crlf_schema_preserved(clean_project: Path) -> None:
    """F-8/C-6: a CRLF v3 SCHEMA keeps CRLF endings on untouched lines after
    migrate; only the version bump and removed handoff lines differ."""
    from brain79.core.migration import migrate_wiki

    wiki_root = _wiki(clean_project)
    v3_text = _downgrade_schema_to_v3(wiki_root)
    crlf_before = v3_text.replace("\n", "\r\n")
    schema_path = wiki_root / "SCHEMA.md"
    schema_path.write_bytes(crlf_before.encode("utf-8"))
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "x.md").write_bytes(b"CRLF-LEGACY-BYTES\n")
    clear_schema_cache()

    migrate_wiki(wiki_root, dry_run=False)

    after = schema_path.read_bytes()
    expected = _expected_v3_to_v4_schema_text(crlf_before).encode("utf-8")
    assert after == expected
    assert after.count(b"\r\n") == expected.count(b"\r\n") > 0
    assert not handoffs_dir.exists()
    assert (wiki_root / "_raw" / "sessions" / "x.md").read_bytes() == b"CRLF-LEGACY-BYTES\n"


def test_migrate_minimal_v3_no_key_synthesis(clean_project: Path) -> None:
    """F-13/C-6: a minimal v3 SCHEMA (no index_layout/unknown_key_policy)
    gains no synthesized keys on the line-level path, and a second apply
    stays a byte-identical no-op."""
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.migration import migrate_wiki

    wiki_root = _wiki(clean_project)
    schema_path = wiki_root / "SCHEMA.md"
    minimal_before = (
        "---\nprofile: software\nschema_version: 3\nhandoff_layout: scoped\n---\n\n# Schema\n\n"
        "| `handoffs/` | `handoff` | `type` | — | Legacy handoffs |\n| `INDEX.md` | `navigation` | `type` | — | Index |\n"
    )
    schema_path.write_text(minimal_before, encoding="utf-8", newline="\n")
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "x.md").write_bytes(b"MINIMAL-LEGACY-BYTES\n")
    clear_schema_cache()

    migrate_wiki(wiki_root, dry_run=False)

    after = schema_path.read_text(encoding="utf-8")
    meta, _ = parse_frontmatter(after)
    assert meta["schema_version"] == 4
    assert "handoff_layout" not in meta
    assert "index_layout" not in meta
    assert "unknown_key_policy" not in meta
    assert "index_layout:" not in after
    assert "unknown_key_policy:" not in after
    assert after == _expected_v3_to_v4_schema_text(minimal_before)
    assert not handoffs_dir.exists()

    snapshot = _tree_snapshot_bytes(wiki_root)
    migrate_wiki(wiki_root, dry_run=False)
    assert _tree_snapshot_bytes(wiki_root) == snapshot


def test_doctor_single_warning_and_symlink_scan(clean_project: Path) -> None:
    """F-9/F-12/C-7: doctor total warning count is exactly 1 on a v3 wiki
    (protocol/wiki_structure skew consolidated), and a symlink-only
    handoffs/ entry on a v4 wiki triggers the legacy warning."""
    from brain79.core.doctor import run_doctor

    wiki_root = _wiki(clean_project)
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "legacy.md").write_bytes(b"LEGACY-BYTES\n")
    clear_schema_cache()

    report = run_doctor(project_root=clean_project, wiki_root=wiki_root)
    warnings = [c for c in report.checks if c.status == "warning"]
    assert len(warnings) == 1
    assert warnings[0].category == "legacy_schema_migration"

    # F-12: symlink-only entry on a now-v4 wiki still triggers one warning.
    (handoffs_dir / "legacy.md").unlink()
    (handoffs_dir / "link.md").symlink_to(wiki_root / "SCHEMA.md")
    _upgrade_schema_to_v4_text(wiki_root)
    clear_schema_cache()
    report2 = run_doctor(project_root=clean_project, wiki_root=wiki_root)
    warnings2 = [c for c in report2.checks if c.status == "warning"]
    assert len(warnings2) == 1
    assert warnings2[0].category == "legacy_schema_migration"


def _upgrade_schema_to_v4_text(wiki_root: Path) -> None:
    """Rewrite the fixture SCHEMA back to a minimal v4 text in place."""
    schema_path = wiki_root / "SCHEMA.md"
    text = schema_path.read_text(encoding="utf-8")
    text = text.replace("schema_version: 3", "schema_version: 4", 1)
    text = text.replace("handoff_layout: scoped\n", "", 1)
    schema_path.write_text(text, encoding="utf-8", newline="\n")


def test_doctor_fix_empty_handoffs_and_copy_failure(
    clean_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F-10/C-7: doctor --fix runs the C-6 migration before the SCHEMA sync,
    so an empty handoffs/ tree is removed and a copy failure leaves the
    SCHEMA byte-identical at v3."""
    import shutil

    from brain79.core.doctor import run_doctor

    wiki_root = _wiki(clean_project)
    handoffs_dir = wiki_root / "handoffs"

    # Empty handoffs/ on a v3 wiki: --fix removes the tree (migrate parity).
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    clear_schema_cache()
    run_doctor(project_root=clean_project, wiki_root=wiki_root, fix=True, force=True)
    clear_schema_cache()
    assert not handoffs_dir.exists()
    from brain79.core.frontmatter import parse_frontmatter

    meta, _ = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    assert meta["schema_version"] == 4

    # Copy failure via doctor --fix: SCHEMA untouched at v3, tree intact.
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "keep.md").write_bytes(b"KEEP-BYTES\n")
    clear_schema_cache()
    schema_path = wiki_root / "SCHEMA.md"
    before_schema = schema_path.read_bytes()

    def failing_copyfile(src: Any, dst: Any) -> Any:
        raise OSError("injected doctor-fix copy failure")

    monkeypatch.setattr(shutil, "copyfile", failing_copyfile)
    run_doctor(project_root=clean_project, wiki_root=wiki_root, fix=True, force=True)
    assert schema_path.read_bytes() == before_schema
    assert (handoffs_dir / "keep.md").read_bytes() == b"KEEP-BYTES\n"


# =========================================================================
# Stage 4 (S4): module deletion, knowledge-rejection retirement, hooks
# =========================================================================


def _git_run(project_root: Path, *args: str, env_extra: dict[str, str] | None = None) -> None:
    import os
    import subprocess

    env = {**os.environ, **env_extra} if env_extra else None
    subprocess.run(
        ["git", "-c", "user.email=s4@example.com", "-c", "user.name=S4", *args],
        cwd=str(project_root),
        check=True,
        capture_output=True,
        env=env,
    )


def _commit_baseline_tracked_article(clean_project: Path) -> Path:
    """Create src/probe.py + a tracked umbrella article, commit via session_commit,
    then commit everything to git so the tree is clean. Returns the code path."""
    (clean_project / "src").mkdir(exist_ok=True)
    code_path = clean_project / "src" / "probe.py"
    code_path.write_text("x = 1\n", encoding="utf-8")
    commit_session(
        {
            "writes": [
                {
                    "path": "features/ripple-probe.md",
                    "content": (
                        "---\n"
                        "type: feature\n"
                        "summary: Ripple probe feature\n"
                        "status: shipped\n"
                        "version: 1.0.0\n"
                        "last_updated: 2026-12-18\n"
                        "applies_to:\n"
                        '  - "src/probe.py"\n'
                        "---\n\n"
                        "# Ripple Probe\n\n## Overview\n\nProbe body.\n"
                    ),
                }
            ],
            "session_summary": "baseline probe commit",
        }
    )
    _git_run(clean_project, "add", "-A")
    _git_run(clean_project, "commit", "-m", "baseline probe")
    return code_path


def test_no_handoff_imports_in_src(clean_project: Path) -> None:
    """AC-8/C-8: handoff modules are deleted; no src file imports them or
    references write_handoff/read_handoff/compute_handoff_freshness."""
    import brain79

    src_root = Path(brain79.__file__).resolve().parent
    assert not (src_root / "core" / "handoff.py").exists()
    assert not (src_root / "core" / "handoff_freshness.py").exists()

    forbidden_identifiers = ("write_handoff", "read_handoff", "compute_handoff_freshness")
    offenders: list[str] = []
    for py_file in sorted(src_root.rglob("*.py")):
        text = py_file.read_text(encoding="utf-8")
        if "core.handoff" in text or "core import handoff" in text:
            offenders.append(f"{py_file.relative_to(src_root)}: imports a handoff module")
        for identifier in forbidden_identifiers:
            if identifier in text:
                offenders.append(f"{py_file.relative_to(src_root)}: references {identifier}")
    assert offenders == []


def test_summary_only_commit_succeeds(clean_project: Path) -> None:
    """AC-9/C-9: summary-only commit (no writes/edits/verified, no handoff key)
    succeeds on a clean tree writing only the raw session log; on a dirty
    tree the pre-removal ripple rejection (unresolved_session_ripple) fires."""
    _commit_baseline_tracked_article(clean_project)
    wiki_root = _wiki(clean_project)

    # Clean tree: succeeds; the only wiki-tree change is the new raw log.
    # Ephemeral runtime caches (.cache/, .locks/) are excluded everywhere in
    # the codebase and are not content writes.
    def _content_snapshot(root: Path) -> dict[str, bytes]:
        return {
            rel: data
            for rel, data in _tree_snapshot_bytes(root).items()
            if not rel.startswith((".cache/", ".locks/"))
        }

    before = _content_snapshot(wiki_root)
    result = commit_session({"session_summary": "summary-only clean probe"})
    assert result is not None
    after = _content_snapshot(wiki_root)
    added = {rel for rel in after if rel not in before}
    changed = {rel for rel in after if rel in before and after[rel] != before[rel]}
    removed = {rel for rel in before if rel not in after}
    assert removed == set()
    assert changed == set(), changed
    assert added and all(rel.startswith("_raw/sessions/") for rel in added), added

    # Dirty tree: modifying the tracked code file makes the summary-only
    # commit hit the same unresolved_session_ripple rejection as the
    # pre-removal no-handoff path, and writes nothing.
    code_path = clean_project / "src" / "probe.py"
    code_path.write_text("x = 2\n", encoding="utf-8")
    raw_count_before = _raw_session_count(clean_project)
    with pytest.raises(ValidationError) as exc_info:
        commit_session({"session_summary": "summary-only dirty probe"})
    assert exc_info.value.rule == "unresolved_session_ripple"
    assert "features/ripple-probe.md" in exc_info.value.message
    assert _raw_session_count(clean_project) == raw_count_before


def test_lifecycle_hooks_no_handoff(clean_project: Path) -> None:
    """AC-10/C-10: SessionStart/Stop hooks neither read nor write handoff
    artifacts (legacy file bytes untouched); Stop drift notice unchanged."""
    from brain79.core.ci_check import run_lifecycle_hook

    wiki_root = _wiki(clean_project)
    handoffs_dir = wiki_root / "handoffs"
    legacy_bytes = b"LEGACY-HOOK-BYTES\n"

    # Drift notice on stop keeps its observable output: baseline-commit a
    # tracked article, dirty the tracked code file; Stop reports the drift
    # and creates no handoffs/ artifact.
    _commit_baseline_tracked_article(clean_project)
    (clean_project / "src" / "probe.py").write_text("x = 99\n", encoding="utf-8")
    drift_result = run_lifecycle_hook(
        "stop",
        client="claude",
        stdin_payload=json.dumps({"session_id": "s4-hook-drift-probe"}),
        project_root=clean_project,
    )
    assert drift_result.get("decision") == "block"
    assert "features/ripple-probe.md" in str(drift_result.get("reason", ""))
    assert not handoffs_dir.exists()
    _git_run(clean_project, "add", "-A")
    # Re-anchor (wiki-commit-sync S1/C-5): this commit intentionally creates
    # governed drift (probe.py at x=99 vs the tracked article), so skip only
    # the new stale-set check via the env bypass.
    _git_run(
        clean_project, "commit", "-m", "dirty probe committed",
        env_extra={"BRAIN79_SKIP_WIKI_CHECK": "1"},
    )

    # Legacy v3 wiki: SessionStart/Stop neither read-modify nor write the
    # legacy handoff file; with no drift, Stop stays silent.
    _downgrade_schema_to_v3(wiki_root)
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / "legacy.md").write_bytes(legacy_bytes)
    clear_schema_cache()

    start_result = run_lifecycle_hook(
        "session-start",
        client="claude",
        stdin_payload=json.dumps({"prompt": "hook probe"}),
        project_root=clean_project,
    )
    assert start_result
    assert "LEGACY-HOOK-BYTES" not in json.dumps(start_result)
    assert (handoffs_dir / "legacy.md").read_bytes() == legacy_bytes

    stop_result = run_lifecycle_hook(
        "stop",
        client="claude",
        stdin_payload=json.dumps({"session_id": "s4-hook-probe"}),
        project_root=clean_project,
    )
    # Whatever the Stop decision (the lock digest is still stale from the
    # probe edit), the legacy file is neither read into the output nor
    # modified, and names no handoff artifact.
    assert "LEGACY-HOOK-BYTES" not in json.dumps(stop_result)
    assert (handoffs_dir / "legacy.md").read_bytes() == legacy_bytes


# ---------------------------------------------------------------------------
# S5 — documentation and wiki sync (AC-11, AC-14; C-11)
# ---------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parent.parent


def _ci_count(text: str) -> int:
    return text.lower().count("handoff")


def test_docs_zero_handoff_occurrences() -> None:
    """AC-11/C-11: root docs and templates carry zero case-insensitive
    occurrences of the removed feature term outside the closed exception set:
    historical wiki changelog entries, one USER_GUIDE upgrade paragraph naming the
    v3-to-v4 migration, and ADR-025 supersession notes inside .brain-79/."""
    zero_files = [
        "README.md",
        "llms.txt",
        "ARCHITECTURE.md",
        "AGENTS.md",
        "CLAUDE.md",
    ]
    offenders: list[str] = []
    for rel in zero_files:
        text = (_REPO_ROOT / rel).read_text(encoding="utf-8")
        count = _ci_count(text)
        if count:
            offenders.append(f"{rel}: {count} occurrence(s)")
    templates_dir = _REPO_ROOT / "src" / "brain79" / "templates"
    for path in sorted(templates_dir.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path.suffix not in {".md", ".txt", ""}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        count = _ci_count(text)
        if count:
            offenders.append(f"{path.relative_to(_REPO_ROOT)}: {count} occurrence(s)")
    assert not offenders, "C-11 zero-surface violations: " + "; ".join(offenders)

    # USER_GUIDE: exactly one paragraph may name the term, and it must be the
    # upgrade paragraph naming the v3-to-v4 migration.
    guide = (_REPO_ROOT / "USER_GUIDE.md").read_text(encoding="utf-8")
    paragraphs = [p for p in guide.split("\n\n") if "handoff" in p.lower()]
    assert len(paragraphs) == 1, (
        f"USER_GUIDE.md must contain exactly one upgrade paragraph naming "
        f"the removed feature, found {len(paragraphs)}"
    )
    upgrade = paragraphs[0].lower()
    assert "migrat" in upgrade and "v3" in upgrade and "v4" in upgrade, (
        "the single USER_GUIDE paragraph must name the v3-to-v4 migration"
    )

    # CHANGELOG: per SPEC-202612-content-synchronization C-8/C-26 the root
    # file is now a pointer carrying zero occurrences, and the historical
    # record (0.22.0 and older) is the closed exception preserved verbatim
    # in the canonical wiki changelog articles.
    changelog = (_REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert _ci_count(changelog) == 0, "root CHANGELOG.md pointer must not name the removed feature"
    wiki_changelog = "".join(
        p.read_text(encoding="utf-8")
        for p in sorted((_REPO_ROOT / ".brain-79" / "changelog").glob("*.md"))
        if p.name != "INDEX.md"
    )
    assert _ci_count(wiki_changelog) > 0, "historical wiki changelog entries must be preserved verbatim"


def test_wiki_adr025_supersedes_handoff_adrs() -> None:
    """AC-14/C-11: .brain-79/ gains ADR-025 superseding ADR-002, ADR-016, and
    the scoped clauses of ADR-024; features/handoff-continuity.md is retired
    and absent from the regenerated INDEX navigation."""
    wiki = _REPO_ROOT / ".brain-79"
    decisions = wiki / "decisions"
    adr025 = sorted(decisions.glob("adr-025-*.md"))
    assert len(adr025) == 1, f"expected exactly one ADR-025 article, found {adr025}"
    text = adr025[0].read_text(encoding="utf-8").lower()
    assert "supersed" in text
    for prior in ("adr-002", "adr-016", "adr-024"):
        assert prior in text, f"ADR-025 must name {prior} as superseded"
    # F-24: ADR-025's superseded scope explicitly names the retired elements.
    assert "handoff_layout" in text, "ADR-025 must name handoff_layout in its superseded scope"
    assert "handoffs/" in text, "ADR-025 must name the handoffs/ elements in its superseded scope"
    # The supersession notes live inside .brain-79/: the superseded ADRs point
    # back at ADR-025 (ADR-024 only for its scoped clauses).
    for prior_file in (
        "adr-002-immutable-handoffs.md",
        "adr-016-handoff-freshness-and-authority-decay.md",
        "adr-024-on-disk-format-stability-and-hierarchical-index.md",
    ):
        prior_text = (decisions / prior_file).read_text(encoding="utf-8").lower()
        assert "adr-025" in prior_text, f"{prior_file} must carry the ADR-025 supersession note"
        assert "supersed" in prior_text, f"{prior_file} must state its superseded scope"
    # F-24: ADR-002/ADR-016 are superseded wholesale (frontmatter status),
    # while ADR-024 keeps status accepted with only its scoped clauses
    # superseded and its standing clauses explicitly preserved.
    import re as _re

    def _status_of(name: str) -> str:
        head = (decisions / name).read_text(encoding="utf-8").split("---", 2)[1]
        m = _re.search(r"^status:\s*(\S+)", head, _re.M)
        return m.group(1) if m else ""

    assert _status_of("adr-002-immutable-handoffs.md") == "superseded"
    assert _status_of("adr-016-handoff-freshness-and-authority-decay.md") == "superseded"
    adr024_text = (
        decisions / "adr-024-on-disk-format-stability-and-hierarchical-index.md"
    ).read_text(encoding="utf-8")
    assert _status_of("adr-024-on-disk-format-stability-and-hierarchical-index.md") == "accepted", (
        "ADR-024 must not be marked superseded wholesale"
    )
    assert "all other clauses" in adr024_text.lower(), (
        "ADR-024 must state that its non-scoped clauses stand"
    )
    assert not (wiki / "features" / "handoff-continuity.md").exists(), (
        "features/handoff-continuity.md must be retired"
    )
    for index_rel in ("INDEX.md", "features/INDEX.md"):
        index_text = (wiki / index_rel).read_text(encoding="utf-8")
        assert "handoff-continuity" not in index_text, f"{index_rel} must not list the retired article"
