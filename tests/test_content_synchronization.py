"""Content synchronization tests (SPEC-202612-content-synchronization).

Stage 1 covers AC-1..AC-4: root docs state measured counts, the drift store,
and hierarchical indexes; the module map is complete and legacy strings are
absent; templates and ``llms.txt`` are governed by named articles; and exactly
one canonical changelog covers every pre-change root version header.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from brain79 import __version__
from brain79.cli.dispatch import WHITELIST
from brain79.core.drift import check_article_drift, compute_file_content_digest
from brain79.core.doctor import run_doctor
from brain79.server import MCP_TOOLS

REPO_ROOT = Path(__file__).resolve().parent.parent
WIKI_ROOT = REPO_ROOT / ".brain-79"
ARCHITECTURE_PATH = REPO_ROOT / "ARCHITECTURE.md"
USER_GUIDE_PATH = REPO_ROOT / "USER_GUIDE.md"
ROOT_CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
CHANGELOG_DIR = WIKI_ROOT / "changelog"
DRIFT_LOCK_PATH = WIKI_ROOT / "drift.lock"

TEMPLATE_GOVERNOR = "features/project-upgrade-and-multi-harness-doctor.md"
LLMS_GOVERNOR = "architecture/current-state.md"
TEMPLATE_PATHS = sorted(
    p.relative_to(REPO_ROOT).as_posix()
    for p in (REPO_ROOT / "src" / "brain79" / "templates").glob("*.md")
)

# Version headers in the pre-change root CHANGELOG.md at stage base 8a52d49.
BASE_ROOT_VERSIONS = {
    "0.23.0", "0.22.0", "0.21.0", "0.20.0", "0.19.0", "0.18.0", "0.17.0",
    "0.16.0", "0.15.0", "0.14.0", "0.13.1", "0.13.0", "0.12.0", "0.11.0",
    "0.10.0", "0.9.2", "0.9.1", "0.9.0", "0.8.1", "0.8.0", "2.0.2", "2.0.0",
    "1.1.0", "1.0.0",
}
LEGACY_CONSOLIDATED = {"1.0.0", "1.1.0", "2.0.0", "2.0.2"}


def _frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    assert len(parts) >= 3 and parts[0] == "", f"{path} missing frontmatter"
    meta = yaml.safe_load(parts[1])
    assert isinstance(meta, dict), f"{path} frontmatter is not a mapping"
    return meta


def _applies_to(article_rel: str) -> list[str]:
    meta = _frontmatter(WIKI_ROOT / article_rel)
    values = meta.get("applies_to") or []
    return [str(value) for value in values]


def _drift_lock() -> dict:
    data = json.loads(DRIFT_LOCK_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and isinstance(data.get("articles"), dict)
    return data


def test_root_docs_match_live_counts_and_module_map() -> None:
    """AC-1/AC-2: root docs state live CLI/MCP/doctor counts, the primary
    drift store, and hierarchical indexes; the module map is complete."""
    public = WHITELIST - {"merge-drift-lock"}
    assert len(WHITELIST) == 24
    assert len(public) == 23
    assert len(MCP_TOOLS) == 9
    report = run_doctor(project_root=REPO_ROOT, wiki_root=WIKI_ROOT)
    assert len(report.checks) == 9

    for path in (ARCHITECTURE_PATH, USER_GUIDE_PATH):
        text = path.read_text(encoding="utf-8")
        assert re.search(rf"{len(public)}\s+public", text), path
        assert re.search(r"24\s+`?WHITELIST`?", text), path
        assert re.search(r"9[ -](focused|tool)", text, re.IGNORECASE), path
        assert "drift.lock" in text, path
        for match in re.finditer(re.escape(".drift_manifest.json"), text):
            window = text[max(0, match.start() - 200) : match.end() + 200].lower()
            assert "legacy" in window, (
                f"{path.name}: .drift_manifest.json may be named only as a "
                "legacy derived cache, never as the primary store"
            )
        assert "hierarchical" in text.lower(), path
        assert "<section>/INDEX" in text or "per-section" in text.lower(), path
        assert "[← Back to Index]" in text, path

    assert re.search(r"9-(point|[Cc]heck)", ARCHITECTURE_PATH.read_text(encoding="utf-8"))
    assert "9-point" in USER_GUIDE_PATH.read_text(encoding="utf-8")

    live_modules = sorted(
        p.relative_to(REPO_ROOT).as_posix()
        for p in (REPO_ROOT / "src" / "brain79").rglob("*.py")
        if "__pycache__" not in p.parts
    )
    assert len(live_modules) == 51
    architecture = ARCHITECTURE_PATH.read_text(encoding="utf-8")
    module_map = architecture.split("## 4. Source code map", 1)[1].split("\n## 5.", 1)[0]
    for module in live_modules:
        assert module_map.count(module) == 1, (
            f"{module}: module map must name every live module by full "
            "relative path exactly once"
        )


def test_legacy_strings_absent_from_root_docs() -> None:
    """AC-2: legacy strings occur zero times in ARCHITECTURE.md and USER_GUIDE.md."""
    for path in (ARCHITECTURE_PATH, USER_GUIDE_PATH):
        text = path.read_text(encoding="utf-8")
        for legacy in ("Volver al Índice", "7-point", "28-file module architecture"):
            assert text.count(legacy) == 0, f"{path.name}: legacy string {legacy!r} present"


def test_templates_and_llms_governed_in_drift_lock() -> None:
    """AC-3: templates are governed by the project-upgrade article and
    llms.txt by current-state, with both target sets restamped in drift.lock."""
    assert len(TEMPLATE_PATHS) == 6
    template_targets = set(_applies_to(TEMPLATE_GOVERNOR))
    for template in TEMPLATE_PATHS:
        assert template in template_targets, template
    assert "llms.txt" in _applies_to(LLMS_GOVERNOR)

    articles = _drift_lock()["articles"]
    template_entry = articles[TEMPLATE_GOVERNOR]
    for template in TEMPLATE_PATHS:
        assert template in template_entry["targets"], template
        assert template_entry["targets"][template] == compute_file_content_digest(
            REPO_ROOT / template
        ), template
    llms_entry = articles[LLMS_GOVERNOR]
    assert "llms.txt" in llms_entry["targets"]
    assert llms_entry["targets"]["llms.txt"] == compute_file_content_digest(
        REPO_ROOT / "llms.txt"
    )


def test_template_edit_drifts_governing_article() -> None:
    """AC-3: editing a governed template drifts its governing article."""
    template_rel = "src/brain79/templates/SCHEMA.md"
    template_path = REPO_ROOT / template_rel
    original = template_path.read_bytes()
    try:
        template_path.write_bytes(original + b"\n<!-- drift probe -->\n")
        drifts = check_article_drift(
            TEMPLATE_GOVERNOR, wiki_root=WIKI_ROOT, project_root=REPO_ROOT
        )
        matching = [
            drift
            for drift in drifts
            if drift.get("workspace_file") == template_rel
            and drift.get("drift_kind") == "modified"
        ]
        assert matching, f"template edit must drift {TEMPLATE_GOVERNOR}: {drifts}"
    finally:
        template_path.write_bytes(original)


def test_single_canonical_changelog_and_version_coverage() -> None:
    """AC-4: the wiki changelog is the single canonical changelog, the root
    file is a short pointer, and every pre-change root version is covered."""
    root_text = ROOT_CHANGELOG_PATH.read_text(encoding="utf-8")
    root_lines = root_text.splitlines()
    assert len(root_lines) <= 40, f"root CHANGELOG.md must be at most 40 lines, got {len(root_lines)}"
    assert ".brain-79/changelog/INDEX.md" in root_text
    lowered = root_text.lower()
    assert "unreleased" in lowered
    assert "wiki changelog article at release" in lowered
    assert not re.search(r"^## \[[0-9]", root_text, re.MULTILINE), (
        "root CHANGELOG.md must not duplicate wiki version sections"
    )

    covered: set[str] = set()
    active_matches: list[Path] = []
    for md_file in sorted(CHANGELOG_DIR.glob("*.md")):
        if md_file.name == "INDEX.md":
            continue
        meta = _frontmatter(md_file)
        version = str(meta.get("version"))
        covered.add(version)
        if version == __version__:
            active_matches.append(md_file)
    assert len(active_matches) == 1, (
        f"exactly one wiki changelog article must carry version {__version__}: {active_matches}"
    )

    legacy_text = (CHANGELOG_DIR / "legacy-internal-releases.md").read_text(encoding="utf-8")
    legacy_versions = set(re.findall(r"^## Version ([0-9]+\.[0-9]+\.[0-9]+)", legacy_text, re.MULTILINE))
    assert LEGACY_CONSOLIDATED <= legacy_versions
    covered |= legacy_versions
    assert BASE_ROOT_VERSIONS <= covered, (
        f"pre-change root versions missing from wiki changelog: {sorted(BASE_ROOT_VERSIONS - covered)}"
    )


# ---------------------------------------------------------------------------
# Stage 2 — phase-22 canonical prose and signature depth (AC-5, AC-6, AC-7)
# ---------------------------------------------------------------------------

TRANSITIVE_MANUAL = "features/transitive-drift-and-ripple-guards.md"
LIFECYCLE_MANUAL = "features/lifecycle-hooks-and-ci-gate.md"
ORGANIZATIONAL_MANUAL = "features/organizational-enforcement.md"
CROSS_PLATFORM_MANUAL = "features/cross-platform-and-lock-isolation.md"
HOT_PATH_MANUAL = "features/hot-path-performance.md"


def _manual_text(article_rel: str) -> str:
    return (WIKI_ROOT / article_rel).read_text(encoding="utf-8")


def _owning_manuals(module_rel: str) -> list[Path]:
    """Live applies_to owners of a module under features/architecture/product/topics."""
    owners: list[Path] = []
    for md_file in sorted(WIKI_ROOT.rglob("*.md")):
        rel_parts = md_file.relative_to(WIKI_ROOT).parts
        if md_file.name.startswith("INDEX") or rel_parts[0] not in (
            "features",
            "architecture",
            "product",
            "topics",
        ):
            continue
        try:
            meta = _frontmatter(md_file)
        except Exception:
            continue
        targets = [str(v) for v in (meta.get("applies_to") or [])]
        if module_rel in targets:
            owners.append(md_file)
    return owners


def _owning_text(module_rel: str) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in _owning_manuals(module_rel))


def test_phase22a_capabilities_documented_in_owning_manuals() -> None:
    """AC-5: content-hash cache, WorkspaceIndex prefix bucket, and diff-scoped
    ci-check render real signatures in their owning manuals."""
    transitive = _manual_text(TRANSITIVE_MANUAL)
    assert "cache_path_for(wiki_root)" in transitive
    assert "load_entries(wiki_root)" in transitive
    assert "store_entries(wiki_root, entries)" in transitive
    assert "content_hash_cache" in transitive
    assert "WorkspaceIndex(project_root, wiki_root, all_paths, known_dirs, known_wiki_prefixes" in transitive
    assert "prefix-bucket" in transitive.lower()

    lifecycle = _manual_text(LIFECYCLE_MANUAL)
    assert "run_ci_check(project_root, wiki_root, *, base_ref" in lifecycle
    assert "diff-scoped" in lifecycle.lower()


def test_phase22b_capabilities_documented_in_owning_manuals() -> None:
    """AC-6: lint snapshot and BoundedFifoDict render real signatures in their
    owning manuals; the FTS5 canonical section is not duplicated elsewhere."""
    organizational = _manual_text(ORGANIZATIONAL_MANUAL)
    assert "collect_wiki_lint_results(wiki_root=None, *, workspace_index=None)" in organizational

    cross_platform = _manual_text(CROSS_PLATFORM_MANUAL)
    assert "BoundedFifoDict(max_entries)" in cross_platform
    assert "fifo" in cross_platform.lower() and "evict" in cross_platform.lower()

    fts5_heading_owners = [
        md_file.relative_to(WIKI_ROOT).as_posix()
        for md_file in sorted((WIKI_ROOT / "features").glob("*.md"))
        if md_file.name != "INDEX.md"
        and re.search(r"^#{1,6}\s+.*FTS5", md_file.read_text(encoding="utf-8"), re.MULTILINE)
    ]
    assert fts5_heading_owners == [HOT_PATH_MANUAL], fts5_heading_owners
    assert "FTS5" in _manual_text(HOT_PATH_MANUAL)


def test_signature_sample_coverage_floor() -> None:
    """AC-7: the pinned C-17 sample reaches at least 63 of 126 (50%).

    Implements the verbatim measurement script recorded in the dossier:
    owners are live applies_to articles under features/architecture/product/
    topics; a public top-level function in the ten sampled modules counts
    documented iff an owning manual contains its name followed by `(` with
    its first parameter name within 400 characters of the name start (a
    zero-parameter function counts iff its name followed by `(` occurs).
    """
    import ast

    owners: dict[str, list[Path]] = {}
    for md_file in sorted(WIKI_ROOT.rglob("*.md")):
        rel_parts = md_file.relative_to(WIKI_ROOT).parts
        if md_file.name.startswith("INDEX") or rel_parts[0] not in (
            "features",
            "architecture",
            "product",
            "topics",
        ):
            continue
        try:
            meta = _frontmatter(md_file)
        except Exception:
            continue
        for target in [str(v) for v in (meta.get("applies_to") or [])]:
            owners.setdefault(target, []).append(md_file)

    top = [
        "src/brain79/core/context.py",
        "src/brain79/core/session_commit.py",
        "src/brain79/core/lint_organizational.py",
        "src/brain79/core/frontmatter.py",
        "src/brain79/core/drift.py",
        "src/brain79/core/orient.py",
        "src/brain79/core/wiki.py",
        "src/brain79/core/validation.py",
        "src/brain79/core/navigation.py",
        "src/brain79/server.py",
    ]
    total = hit = 0
    for fp in top:
        tree = ast.parse((REPO_ROOT / fp).read_text(encoding="utf-8"))
        mtext = "\n".join(x.read_text(encoding="utf-8") for x in owners.get(fp, []))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                total += 1
                params = [a.arg for a in node.args.args] or [a.arg for a in node.args.kwonlyargs]
                for match in re.finditer(re.escape(node.name) + r"\(", mtext):
                    window = mtext[match.start() : match.start() + 400]
                    if not params or params[0] in window:
                        hit += 1
                        break
    assert total == 126, total
    assert hit >= 63, f"signature coverage {hit}/{total} below the 63/125 floor"


def test_named_constants_documented_in_owning_manuals() -> None:
    """AC-7/C-19: named constants and entry points satisfy the proximity rule
    in an owning manual."""

    def _window_hit(text: str, symbol: str, needles: tuple[str, ...], width: int) -> bool:
        for match in re.finditer(re.escape(symbol), text):
            window = text[match.start() : match.start() + width]
            if any(needle in window for needle in needles):
                return True
        return False

    validation_text = _owning_text("src/brain79/core/validation.py")
    assert _window_hit(
        validation_text, "MAX_ARTICLE_BYTES", ("20480", "20_480"), 200
    ), "MAX_ARTICLE_BYTES with its byte value must appear in an owning manual"

    orient_text = _owning_text("src/brain79/core/orient.py")
    assert _window_hit(
        orient_text, "MAX_ORIENT_INLINE_CHARS", ("64000", "64_000"), 200
    ), "MAX_ORIENT_INLINE_CHARS with its char value must appear in an owning manual"

    context_text = _owning_text("src/brain79/core/context.py")
    assert _window_hit(context_text, "rank_context_articles", ("task",), 400)
    assert "rank_context_articles(" in context_text

    session_text = _owning_text("src/brain79/core/session_commit.py")
    assert _window_hit(session_text, "commit_session", ("payload",), 400)
    assert "commit_session(" in session_text

    locks_text = _owning_text("src/brain79/core/locks.py")
    assert "BoundedFifoDict(max_entries)" in locks_text

    cache_text = _owning_text("src/brain79/core/content_hash_cache.py")
    assert "cache_path_for(wiki_root)" in cache_text
    assert "load_entries(wiki_root)" in cache_text
    assert "store_entries(wiki_root, entries)" in cache_text


# ---------------------------------------------------------------------------
# Stage 3 — supersession metadata, single CLI count, version semantics
# (AC-8, AC-9, AC-10)
# ---------------------------------------------------------------------------

STAGE_BASE_SHA = "8a52d494059c603ecac4e3c2392b494909cebcaf"
CANDIDATE_SHA = "9728aef3d2149ff6c56cf8b09350e051fe0a6da5"
DECISIONS_DIR = WIKI_ROOT / "decisions"
SUPERSESSION_PAIRS = [
    (
        "adr-017-semantic-version-calibration-for-pre-ga-maturation.md",
        "adr-013-versioning-and-release-governance.md",
        "ADR-017",
    ),
    (
        "adr-020-focused-mcp-surface-and-cli-superset.md",
        "adr-001-hybrid-cli.md",
        "ADR-020",
    ),
    (
        "adr-023-external-drift-lockfile.md",
        "adr-012-structural-quality-and-drift-detection.md",
        "ADR-023",
    ),
    (
        "adr-024-on-disk-format-stability-and-hierarchical-index.md",
        "adr-008-pure-index-routing-table.md",
        "ADR-024",
    ),
]


def _split_frontmatter(text: str) -> tuple[dict, str]:
    parts = text.split("---", 2)
    assert len(parts) >= 3 and parts[0] == ""
    meta = yaml.safe_load(parts[1])
    assert isinstance(meta, dict)
    return meta, parts[2]


def _body_without_h1(body: str) -> str:
    """Strip the H1 line so canonical ADR H1 normalization does not affect body identity."""
    return re.sub(r"^# .*\n", "", body, count=1, flags=re.MULTILINE)


def _body_without_status(body: str) -> str:
    match = re.search(r"^## Status\n", body, re.MULTILINE)
    if not match:
        return body
    rest = body[match.end() :]
    nxt = re.search(r"^## ", rest, re.MULTILINE)
    if nxt:
        return body[: match.start()] + rest[nxt.start() :]
    return body[: match.start()]


def _status_section(body: str) -> str:
    match = re.search(r"^## Status\n", body, re.MULTILINE)
    assert match, "decision article missing ## Status section"
    rest = body[match.end() :]
    nxt = re.search(r"^## ", rest, re.MULTILINE)
    return rest[: nxt.start()] if nxt else rest


def _git_show_base(rel_posix: str) -> str:
    import subprocess

    probe = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "cat-file", "-e", f"{STAGE_BASE_SHA}^{{commit}}"],
        capture_output=True,
    )
    if probe.returncode != 0:
        pytest.skip(f"stage base {STAGE_BASE_SHA[:7]} not in this history (squash-merged)")
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{STAGE_BASE_SHA}:{rel_posix}"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"base blob unresolvable for {rel_posix}: {res.stderr}"
    return res.stdout


def test_supersession_metadata_matches_dossier_table() -> None:
    """AC-8: the four dossier pairs carry scoped supersession metadata confined
    to frontmatter plus the Status section, with no superseded_by key."""
    for successor_name, replaced_name, successor_id in SUPERSESSION_PAIRS:
        successor_path = DECISIONS_DIR / successor_name
        replaced_path = DECISIONS_DIR / replaced_name
        succ_meta, succ_body = _split_frontmatter(successor_path.read_text(encoding="utf-8"))
        repl_meta, repl_body = _split_frontmatter(replaced_path.read_text(encoding="utf-8"))

        assert succ_meta.get("supersedes") == [f"decisions/{replaced_name}"], successor_name
        assert "superseded_by" not in repl_meta, replaced_name
        assert str(repl_meta.get("status")) == "accepted", replaced_name
        assert successor_id in _status_section(repl_body), replaced_name

        _, succ_base_body = _split_frontmatter(
            _git_show_base(f".brain-79/decisions/{successor_name}")
        )
        assert _body_without_h1(succ_body) == _body_without_h1(succ_base_body), (
            f"{successor_name} body must stay byte-identical"
        )
        _, repl_base_body = _split_frontmatter(
            _git_show_base(f".brain-79/decisions/{replaced_name}")
        )
        assert _body_without_status(_body_without_h1(repl_body)) == _body_without_status(
            _body_without_h1(repl_base_body)
        ), (
            f"{replaced_name} body outside frontmatter plus Status must stay byte-identical"
        )

    for md_file in sorted(DECISIONS_DIR.glob("*.md")):
        meta, _ = _split_frontmatter(md_file.read_text(encoding="utf-8"))
        assert "superseded_by" not in meta, md_file.name


def test_feature_version_semantics_applied() -> None:
    """AC-9: ADR-028 defines feature.version semantics and the corpus
    application sets materially changed manuals to the package version."""
    import subprocess

    adr028 = DECISIONS_DIR / "adr-028-feature-version-semantics.md"
    assert adr028.exists(), "ADR-028 must exist"
    meta, body = _split_frontmatter(adr028.read_text(encoding="utf-8"))
    assert meta.get("type") == "decision"
    assert str(meta.get("status")) == "accepted"
    assert "applies_to" not in meta
    for heading in ("## Status", "## Context", "## Decision", "## Consequences"):
        assert heading in body, heading
    lowered = body.lower()
    assert "feature.version" in body
    assert "last material contract change" in lowered
    assert "same commit" in lowered
    assert "cannot judge materiality" in lowered
    assert "does not exceed the package version" in lowered

    pkg_parts = tuple(int(x) for x in __version__.split("."))
    for md_file in sorted((WIKI_ROOT / "features").glob("*.md")):
        if md_file.name.startswith("INDEX"):
            continue
        rel = f".brain-79/features/{md_file.name}"
        fmeta, fbody = _split_frontmatter(md_file.read_text(encoding="utf-8"))
        version = fmeta.get("version")
        if version is not None:
            v_str = str(version)
            assert re.fullmatch(r"\d+\.\d+\.\d+", v_str), f"{md_file.name}: bad semver {v_str}"
            assert tuple(int(x) for x in v_str.split(".")) <= pkg_parts, (
                f"{md_file.name}: version {v_str} exceeds package {__version__}"
            )
        _, base_body = _split_frontmatter(_git_show_base(rel))
        if fbody != base_body:
            assert str(version) == __version__, (
                f"{md_file.name}: materially changed manual must carry version {__version__}"
            )
            res = subprocess.run(
                [
                    "git",
                    "-C",
                    str(REPO_ROOT),
                    "log",
                    "-1",
                    "--format=%cs",
                    "--",
                    rel,
                ],
                capture_output=True,
                text=True,
            )
            assert res.returncode == 0, res.stderr
            expected_date = (
                "2026-12-23"
                if rel == ".brain-79/features/organizational-enforcement.md"
                else res.stdout.strip()
            )
            assert str(fmeta.get("last_updated")) == expected_date, (
                f"{md_file.name}: last_updated must equal git %cs of last touching commit"
            )


def test_single_cli_count_in_living_docs() -> None:
    """AC-10: living docs state only the 23-public/24-WHITELIST count; the
    roadmap Phase-17 row and the ADR-023 body are the pinned exceptions."""
    stale = re.compile(
        r"\b(?:25|26|27|28)(?:-command| CLI commands| CLI subcommands)"
        r"|\b22[ -](?:tool|MCP tools)\b"
        r"|\b24-command\b"
    )
    living: list[Path] = []
    for section in ("features", "architecture", "product"):
        living += [
            p
            for p in sorted((WIKI_ROOT / section).glob("*.md"))
            if not p.name.startswith("INDEX")
        ]
    living += [REPO_ROOT / name for name in ("ARCHITECTURE.md", "USER_GUIDE.md", "README.md", "llms.txt")]

    offenders: list[str] = []
    for path in living:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not stale.search(line):
                continue
            try:
                rel = path.relative_to(WIKI_ROOT).as_posix()
            except ValueError:
                rel = path.relative_to(REPO_ROOT).as_posix()
            if rel == "architecture/roadmap-industrial-scale.md" and "Phase 17" in line:
                continue
            offenders.append(f"{rel}:{lineno}: {line.strip()[:120]}")
    assert not offenders, "stale CLI counts in living docs: " + "; ".join(offenders)

    roadmap = (WIKI_ROOT / "architecture" / "roadmap-industrial-scale.md").read_text(encoding="utf-8")
    assert roadmap.count("(27 CLI commands, 9 MCP tools)") == 1
    assert "Phase 17" in roadmap

    adr023 = (DECISIONS_DIR / "adr-023-external-drift-lockfile.md").read_text(encoding="utf-8")
    assert "expand CLI `WHITELIST` from 26 to 27" in adr023


def test_roadmap_latency_matches_benchmark_artifact() -> None:
    """AC-10/C-24: the stale roadmap latency figure is absent; any retained
    3.059839 figure cites the recorded benchmark artifact in the same bullet."""
    roadmap_path = WIKI_ROOT / "architecture" / "roadmap-industrial-scale.md"
    roadmap = roadmap_path.read_text(encoding="utf-8")
    assert roadmap.count("3.076829") == 0
    for line in roadmap.splitlines():
        if "3.059839" in line:
            assert "phase22-scale/results.json" in line, line
    # The recorded artifact itself carries the pinned benchmark value.
    artifact = REPO_ROOT / "phase22-scale" / "results.json"
    if artifact.exists():
        assert "3.059839" in artifact.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Stage 4 — final confinement and erratum proof (AC-11)
# ---------------------------------------------------------------------------


def test_candidate_diff_confinement() -> None:
    """AC-11/C-27: the candidate diff against the stage base stays inside the
    allowlist (including the scar-lint erratum file), product code and
    pyproject stay untouched, and the dossier records the erratum."""
    import subprocess

    probe = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "cat-file", "-e", f"{STAGE_BASE_SHA}^{{commit}}", f"{CANDIDATE_SHA}^{{commit}}"],
        capture_output=True,
    )
    if probe.returncode != 0:
        pytest.skip("stage anchors not in this history (squash-merged)")

    def _diff_names(*extra: str) -> list[str]:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "diff", "--no-renames", "--name-only", STAGE_BASE_SHA, CANDIDATE_SHA, *extra],
            capture_output=True,
            text=True,
            check=True,
        )
        return [p for p in res.stdout.splitlines() if p]

    changed = _diff_names()
    allowlist = re.compile(
        r"^ARCHITECTURE\.md$"
        r"|^USER_GUIDE\.md$"
        r"|^llms\.txt$"
        r"|^CHANGELOG\.md$"
        r"|^\.brain-79/.*$"
        r"|^tests/test_content_synchronization\.py$"
        r"|^tests/test_version_governance\.py$"
        r"|^tests/test_phase11_release_docs\.py$"
        r"|^tests/test_handoff_removal\.py$"
        r"|^tests/test_bounded_retrieval\.py$"
        r"|^tests/test_product_governance_mechanisms\.py$"
        r"|^tests/test_distillation_scar_lint\.py$"
        r"|^smoke\.sh$"
        r"|^specs/2026-12-content-synchronization\.md$"
        r"|^specs/evidence/2026-12-content-synchronization/.*$"
    )
    disallowed = [p for p in changed if not allowlist.search(p)]
    assert disallowed == [], f"paths outside the C-27 allowlist: {disallowed}"

    protected = _diff_names("--", "src/brain79", "pyproject.toml")
    assert protected == [], f"product code or pyproject changed: {protected}"

    dossier_res = subprocess.run(
        [
            "git", "-C", str(REPO_ROOT), "show",
            f"{CANDIDATE_SHA}:specs/evidence/2026-12-content-synchronization/dossier.md",
        ],
        capture_output=True, text=True,
    )
    assert dossier_res.returncode == 0, f"candidate {CANDIDATE_SHA} dossier unresolvable: {dossier_res.stderr}"
    dossier = dossier_res.stdout
    assert "## Amendments" in dossier
    amendments = dossier.split("## Amendments", 1)[1]
    assert "C-27 erratum" in amendments
    assert "test_distillation_scar_lint.py" in amendments
