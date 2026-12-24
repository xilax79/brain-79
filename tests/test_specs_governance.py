"""Mechanical governance tests for external feature specifications (ADR-019 as amended by ADR-026).

Enforces repository-level specification invariants in CI:
1. One-way reference boundary: no .brain-79/ article may match specs/ in applies_to.
2. Freeze legacy phase design docs inside .brain-79/architecture/ (no new spec-like docs).
3. Validate specs/TEMPLATE.md structure, naming/spec_id conventions, uniqueness,
   R-X.Y <-> AC-* traceability, related_wiki/target_wiki existence, and implemented
   distillation closure gates.
"""

from __future__ import annotations

from pathlib import Path
import re

import pytest

from brain79.core.drift import WorkspaceIndex, match_applies_to_pattern
from brain79.core.frontmatter import parse_frontmatter

REPO_ROOT = Path(__file__).resolve().parent.parent
WIKI_ROOT = REPO_ROOT / ".brain-79"
SPECS_ROOT = REPO_ROOT / "specs"

ACTIVE_SPEC_STATUSES = frozenset({"draft", "approved", "in_progress"})
CLOSED_SPEC_STATUSES = frozenset({"implemented", "superseded", "abandoned"})
VALID_VERIFICATION_METHODS = frozenset({"test", "inspection", "demo", "ci"})

# Emptied on 2026-11-21 upon completing specs/archive/2026-11-legacy-design-doc-migration.md
LEGACY_ARCHITECTURE_SPECS_ALLOWLIST: frozenset[str] = frozenset()

REQUIRED_TEMPLATE_SECTIONS = (
    "## Problem statement and goal",
    "## Non-goals (out of scope)",
    "## Dependencies",
    "## Constraints and invariants",
    "## Open questions",
    "## Requirements (EARS)",
    "## Interface and error contract",
    "## Migration and rollout",
    "## Acceptance criteria (Given / When / Then)",
    "## Wiki impact map",
    "## Verification gate",
    "## Amendments",
    "## Wiki distillation checklist (post-implementation)",
)

PHASE_FILENAME_RE = re.compile(r"^phase-(\d{2,3})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
ADHOC_FILENAME_RE = re.compile(r"^(\d{4})-(\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
REQ_ID_RE = re.compile(r"(?m)^-\s+\*\*(R-\d+\.\d+)\*\*:")
AC_HEADING_RE = re.compile(r"(?m)^###\s+(AC-[\w.-]+)\b")
VERIFIES_RE = re.compile(r"(?m)^-\s+\*\*Verifies\*\*:\s*(.+)$")
METHOD_RE = re.compile(r"(?m)^-\s+\*\*Method\*\*:\s*`?(test|inspection|demo|ci)`?(?:\s+#.*)?$")
TEST_REF_RE = re.compile(r"(?m)^-\s+\*\*Test ref\*\*:\s*(.+)$")
REQ_TOKEN_RE = re.compile(r"\bR-\d+\.\d+\b")
SPEC_LIKE_BODY_RE = re.compile(r"(?m)^(?:###\s+R-\d+\.\d+\b|-\s+\*\*R-\d+\.\d+\*\*:|##\s+Acceptance criteria\b)")


def _extract_section(body: str, heading: str) -> str:
    """Return text under a specific ## H2 heading up to the next ## H2 heading."""
    pattern = re.compile(rf"(?m)^{re.escape(heading)}\s*$")
    match = pattern.search(body)
    if not match:
        return ""
    rest = body[match.end() :]
    next_h2 = re.search(r"(?m)^##\s+", rest)
    return rest[: next_h2.start()] if next_h2 else rest


def _extract_impact_map_targets(body: str) -> list[str]:
    """Extract target .brain-79/ article paths from the ## Wiki impact map table."""
    section = _extract_section(body, "## Wiki impact map")
    targets: list[str] = []
    for raw_line in section.splitlines():
        line = raw_line.strip()
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        # Skip header and divider rows
        if cells[0].lower().startswith("new or modified") or set(cells[0]) <= {"-", ":", " "}:
            continue
        target_cell = cells[1].strip("` ")
        if not target_cell or "<" in target_cell or target_cell in {"—", "-"}:
            continue
        targets.append(target_cell)
    return targets


def _validate_filename_and_spec_id(spec_path: Path, spec_id: str) -> list[str]:
    """Verify deterministic naming and spec_id <-> filename correspondence."""
    fname = spec_path.name
    phase_m = PHASE_FILENAME_RE.match(fname)
    if phase_m:
        phase_num = int(phase_m.group(1))
        expected_id = f"SPEC-{phase_num:03d}"
        if spec_id != expected_id:
            return [f"{fname}: spec_id '{spec_id}' does not match phase filename (expected '{expected_id}')."]
        return []

    adhoc_m = ADHOC_FILENAME_RE.match(fname)
    if adhoc_m:
        yyyy, mm, slug = adhoc_m.groups()
        expected_id = f"SPEC-{yyyy}{mm}-{slug}"
        if spec_id != expected_id:
            return [f"{fname}: spec_id '{spec_id}' does not match ad-hoc filename (expected '{expected_id}')."]
        return []

    return [
        f"{fname}: invalid spec filename; expected 'phase-<NN>-<slug>.md' or 'YYYY-MM-<slug>.md'."
    ]


def _normalize_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return []


def validate_spec_file(
    spec_path: Path,
    *,
    wiki_root: Path,
    repo_root: Path,
    is_archived: bool,
) -> list[str]:
    """Validate a single specification file under ADR-019 as amended by ADR-026 and return violations."""
    errors: list[str] = []
    content = spec_path.read_text(encoding="utf-8").replace("\r\n", "\n")

    if not content.startswith("---\n"):
        return [f"{spec_path.name}: missing YAML frontmatter."]

    meta, body = parse_frontmatter(content)
    meta = meta or {}

    # spec79 schema-2 specs are governed by the spec79 contract (frozen_sha256 hash
    # over the C-n behavioral contract, validated by the spec79 validator), not by
    # the ADR-019 legacy format (related_wiki/target_wiki, R-X.Y <-> AC traceability,
    # wiki distillation checklist). Only those legacy-format requirements are skipped
    # below for schema-2 specs; all other checks still apply.
    is_spec_schema_2 = str(meta.get("spec_schema", "")).strip() == "2"
    required_fields: tuple[str, ...] = ("spec_id", "title", "status", "owner", "last_updated")
    if not is_spec_schema_2:
        required_fields = (*required_fields, "related_wiki")
    for field in required_fields:
        if not meta.get(field):
            errors.append(f"{spec_path.name}: missing required frontmatter field '{field}'.")

    spec_id = str(meta.get("spec_id", "")).strip()
    if spec_id:
        errors.extend(_validate_filename_and_spec_id(spec_path, spec_id))

    status = str(meta.get("status", "")).strip().lower()
    if is_archived:
        if status not in CLOSED_SPEC_STATUSES:
            errors.append(
                f"{spec_path.name}: archived spec must have status in {sorted(CLOSED_SPEC_STATUSES)}, got '{status}'."
            )
    else:
        if status not in ACTIVE_SPEC_STATUSES:
            errors.append(
                f"{spec_path.name}: active spec in specs/ must have status in {sorted(ACTIVE_SPEC_STATUSES)}, "
                f"got '{status}' (closed specs must be moved to specs/archive/)."
            )

    # dossier (schema-2 only): pinned literal path by lifecycle location, and the file must exist
    if is_spec_schema_2:
        stem = spec_path.name.removesuffix(".md")
        expected_dossier = (
            f"specs/archive/{stem}/evidence/dossier.md"
            if is_archived
            else f"specs/evidence/{stem}/dossier.md"
        )
        dossier = meta.get("dossier")
        if not isinstance(dossier, str) or not dossier.strip():
            errors.append(
                f"{spec_path.name}: schema-2 spec must declare a non-empty string 'dossier' frontmatter field."
            )
        elif dossier != expected_dossier:
            errors.append(
                f"{spec_path.name}: dossier '{dossier}' must equal '{expected_dossier}' resolved from the repository root."
            )
        elif not (repo_root / expected_dossier).is_file():
            errors.append(f"{spec_path.name}: dossier file '{expected_dossier}' does not exist.")

    # related_wiki: must always be relative to .brain-79/ and exist
    for rel_str in _normalize_list(meta.get("related_wiki")):
        if rel_str.startswith(".brain-79/"):
            errors.append(
                f"{spec_path.name}: related_wiki entry '{rel_str}' must be relative to .brain-79/ (omit prefix)."
            )
        elif not (wiki_root / rel_str).is_file():
            errors.append(
                f"{spec_path.name}: related_wiki target '{rel_str}' does not exist under {wiki_root.name}/."
            )

    # target_wiki: relative format always checked; non-empty & existing required when status == implemented
    target_wiki = _normalize_list(meta.get("target_wiki"))
    if status == "implemented" and not target_wiki and not is_spec_schema_2:
        errors.append(
            f"{spec_path.name}: implemented spec must declare at least one target_wiki entry to verify distillation."
        )
    for tgt_str in target_wiki:
        if tgt_str.startswith(".brain-79/"):
            errors.append(
                f"{spec_path.name}: target_wiki entry '{tgt_str}' must be relative to .brain-79/ (omit prefix)."
            )
        elif status == "implemented" and not is_spec_schema_2 and not (wiki_root / tgt_str).is_file():
            errors.append(
                f"{spec_path.name}: implemented spec target_wiki '{tgt_str}' does not exist under {wiki_root.name}/."
            )

    # Gate: approved/in_progress/implemented specs cannot retain unresolved open questions
    if status in {"approved", "in_progress", "implemented"}:
        open_q_section = _extract_section(body, "## Open questions")
        if re.search(r"(?m)^-\s+\[\s\]\s+", open_q_section):
            errors.append(
                f"{spec_path.name}: status '{status}' is forbidden while unresolved '- [ ]' items remain in ## Open questions."
            )

    # Requirements and Acceptance Criteria traceability
    req_ids = [] if is_spec_schema_2 else REQ_ID_RE.findall(body)
    if not req_ids and not is_spec_schema_2:
        errors.append(f"{spec_path.name}: no requirements matching '- **R-X.Y**:' found.")
    req_id_set = set(req_ids)
    if len(req_ids) != len(req_id_set):
        errors.append(f"{spec_path.name}: duplicate requirement IDs detected.")

    ac_section = _extract_section(body, "## Acceptance criteria (Given / When / Then)")
    ac_matches = list(AC_HEADING_RE.finditer(ac_section))
    if not ac_matches:
        errors.append(f"{spec_path.name}: no acceptance criteria matching '### AC-*' found.")

    verified_reqs: set[str] = set()
    for idx, match in enumerate(ac_matches):
        ac_id = match.group(1)
        start = match.end()
        end = ac_matches[idx + 1].start() if idx + 1 < len(ac_matches) else len(ac_section)
        block = ac_section[start:end]

        verifies_match = VERIFIES_RE.search(block)
        if not verifies_match:
            errors.append(f"{spec_path.name}: {ac_id} is missing '- **Verifies**: R-X.Y'.")
        elif not is_spec_schema_2:
            referenced = REQ_TOKEN_RE.findall(verifies_match.group(1))
            if not referenced:
                errors.append(f"{spec_path.name}: {ac_id} Verifies line contains no valid R-X.Y IDs.")
            for ref in referenced:
                if ref not in req_id_set:
                    errors.append(f"{spec_path.name}: {ac_id} references unknown requirement '{ref}'.")
                verified_reqs.add(ref)

        method_match = METHOD_RE.search(block)
        method_val = method_match.group(1) if method_match else ""
        if method_val not in VALID_VERIFICATION_METHODS:
            errors.append(
                f"{spec_path.name}: {ac_id} must declare '- **Method**:' in {sorted(VALID_VERIFICATION_METHODS)}."
            )

        # Closure gate for implemented specs: Test ref must be concrete (and exist on disk for Method: test)
        if status == "implemented":
            test_ref_match = TEST_REF_RE.search(block)
            if not test_ref_match:
                errors.append(f"{spec_path.name}: {ac_id} is missing '- **Test ref**:' required for implemented specs.")
            else:
                raw_ref = test_ref_match.group(1).split("#", 1)[0].strip()
                cleaned_ref = raw_ref.strip("` ")
                if not cleaned_ref or cleaned_ref.upper() == "TBD" or "<" in cleaned_ref:
                    errors.append(
                        f"{spec_path.name}: {ac_id} has unresolved Test ref '{cleaned_ref}' in implemented spec."
                    )
                elif method_val == "test":
                    # Support comma-separated node IDs (e.g., `tests/test_a.py::test_x`, `tests/test_b.py::test_y`)
                    for part in [p.strip("` ") for p in raw_ref.split(",") if p.strip("` ")]:
                        file_part = part.split("::", 1)[0].strip()
                        if not file_part or not (repo_root / file_part).is_file():
                            errors.append(
                                f"{spec_path.name}: {ac_id} Test ref file '{file_part}' does not exist."
                            )

    uncovered = sorted(req_id_set - verified_reqs) if not is_spec_schema_2 else []
    if uncovered:
        errors.append(f"{spec_path.name}: requirements not covered by any AC: {uncovered}.")

    # Closure gate for implemented specs: distillation checklist and wiki impact map
    if status == "implemented" and not is_spec_schema_2:
        checklist_section = _extract_section(body, "## Wiki distillation checklist (post-implementation)")
        if not re.search(r"(?m)^-\s+\[[xX]\]\s+", checklist_section):
            errors.append(
                f"{spec_path.name}: implemented spec must contain completed '- [x]' items in ## Wiki distillation checklist."
            )
        if re.search(r"(?m)^-\s+\[\s\]\s+", checklist_section):
            errors.append(
                f"{spec_path.name}: implemented spec still has unchecked '- [ ]' items in ## Wiki distillation checklist."
            )
        for impact_target in _extract_impact_map_targets(body):
            norm_tgt = impact_target.removeprefix(".brain-79/")
            if not (wiki_root / norm_tgt).is_file():
                errors.append(
                    f"{spec_path.name}: Wiki impact map target '{impact_target}' does not exist under {wiki_root.name}/."
                )

    return errors


def validate_specs_directory(specs_root: Path, *, wiki_root: Path, repo_root: Path) -> list[str]:
    """Validate all active and archived ADR-019 specs, allowed subdirs, and global spec_id uniqueness."""
    all_errors: list[str] = []
    seen_ids: dict[str, str] = {}

    # Evidence predicate (C-19): stems of active specs/*.md files other than TEMPLATE.md.
    active_evidence_stems: set[str] = set()
    for spec_file in sorted(specs_root.glob("*.md")):
        if spec_file.name == "TEMPLATE.md":
            continue
        content = spec_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        if content.startswith("---\n"):
            meta, _ = parse_frontmatter(content)
            if str((meta or {}).get("status", "")).strip().lower() in ACTIVE_SPEC_STATUSES:
                active_evidence_stems.add(spec_file.name.removesuffix(".md"))

    for child in sorted(specs_root.iterdir()):
        if child.name == "evidence":
            if not child.is_dir():
                all_errors.append("Path 'specs/evidence' exists but is not a directory.")
            continue
        if child.name == "archive":
            if not child.is_dir():
                all_errors.append("Path 'specs/archive' exists but is not a directory.")
            continue
        if child.is_dir():
            all_errors.append(
                f"Unexpected subdirectory 'specs/{child.name}/'; only 'specs/archive/', 'specs/evidence/', and 'specs/archive/legacy/' are allowed."
            )

    evidence_dir = specs_root / "evidence"
    if evidence_dir.is_dir():
        for child in sorted(evidence_dir.iterdir()):
            if not child.is_dir():
                all_errors.append(
                    f"Unexpected entry 'specs/evidence/{child.name}' under 'specs/evidence/'; "
                    "only directories named for active specs are allowed."
                )
            elif child.name not in active_evidence_stems:
                all_errors.append(
                    f"Orphan evidence directory 'specs/evidence/{child.name}/' matches no active spec."
                )

    archive_dir = specs_root / "archive"
    if archive_dir.is_dir():
        for child in sorted(archive_dir.iterdir()):
            if not child.is_dir() or child.name == "legacy":
                continue
            # spec79 closure bundle: specs/archive/<stem>/ beside specs/archive/<stem>.md,
            # holding archived evidence under its evidence/ subtree only.
            if (archive_dir / f"{child.name}.md").is_file():
                for bundle_child in sorted(child.iterdir()):
                    if bundle_child.name != "evidence" or not bundle_child.is_dir():
                        all_errors.append(
                            f"Unexpected content '{bundle_child.name}' in closure bundle 'specs/archive/{child.name}/'; "
                            "only its 'evidence/' subtree is allowed."
                        )
                continue
            all_errors.append(
                f"Unexpected subdirectory 'specs/archive/{child.name}/'; only 'specs/archive/legacy/' is allowed."
            )

    candidates: list[tuple[Path, bool]] = []
    for spec_file in sorted(specs_root.glob("*.md")):
        if spec_file.name == "TEMPLATE.md":
            continue
        candidates.append((spec_file, False))

    if archive_dir.is_dir():
        for spec_file in sorted(archive_dir.glob("*.md")):
            candidates.append((spec_file, True))

    for spec_file, is_archived in candidates:
        all_errors.extend(
            validate_spec_file(spec_file, wiki_root=wiki_root, repo_root=repo_root, is_archived=is_archived)
        )
        content = spec_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        if content.startswith("---\n"):
            meta, _ = parse_frontmatter(content)
            sid = str((meta or {}).get("spec_id", "")).strip()
            if sid:
                rel_name = spec_file.relative_to(specs_root).as_posix()
                if sid in seen_ids:
                    all_errors.append(f"Duplicate spec_id '{sid}' in '{seen_ids[sid]}' and '{rel_name}'.")
                else:
                    seen_ids[sid] = rel_name

    return all_errors


def _pattern_targets_specs(pattern: str, ws_index: WorkspaceIndex) -> bool:
    """Return True if an applies_to pattern explicitly or via broad glob matches specs/."""
    norm = re.sub(r"^(?:\./)+", "", pattern.strip().replace("\\", "/"))
    if (
        norm == "specs"
        or norm.startswith("specs/")
        or norm == ".brain-79/specs"
        or norm.startswith(".brain-79/specs/")
        or "/specs/" in norm
    ):
        return True
    probe_paths = ("specs/TEMPLATE.md", "specs/phase-13-probe.md", "specs/archive/phase-12-probe.md")
    return any(
        match_applies_to_pattern(
            pattern,
            probe,
            known_dirs=ws_index.known_dirs,
            known_wiki_prefixes=ws_index.known_wiki_prefixes,
        )
        for probe in probe_paths
    )


def test_wiki_applies_to_forbids_specs_directory() -> None:
    """No governed .brain-79/ article may match specs/ in applies_to (ADR-019 one-way boundary)."""
    ws_index = WorkspaceIndex.build(REPO_ROOT, WIKI_ROOT)
    violations: list[str] = []
    for md_file in sorted(WIKI_ROOT.rglob("*.md")):
        rel = md_file.relative_to(WIKI_ROOT)
        if rel.parts[0] in ("_raw", ".locks") or rel.as_posix() in ("INDEX.md", "SCHEMA.md"):
            continue
        content = md_file.read_text(encoding="utf-8").replace("\r\n", "\n")
        if not content.startswith("---\n"):
            continue
        meta, _ = parse_frontmatter(content)
        for pat in _normalize_list((meta or {}).get("applies_to")):
            if _pattern_targets_specs(pat, ws_index):
                violations.append(f"{rel.as_posix()}: applies_to pattern '{pat}' matches forbidden specs/ directory")
    assert not violations, "\n".join(violations)


def test_no_new_design_specs_in_living_wiki_dirs() -> None:
    """Prevent adding new phase/feature design specs inside living wiki directories."""
    violations: list[str] = []
    for folder in ("architecture", "features", "product", "topics"):
        target_dir = WIKI_ROOT / folder
        if not target_dir.is_dir():
            continue
        for md_file in sorted(target_dir.glob("*.md")):
            if folder == "architecture" and md_file.name in LEGACY_ARCHITECTURE_SPECS_ALLOWLIST:
                continue
            if md_file.name.endswith(("-design.md", "-spec.md")):
                violations.append(f"{folder}/{md_file.name}: forbidden spec/design filename inside .brain-79/{folder}/")
                continue
            content = md_file.read_text(encoding="utf-8").replace("\r\n", "\n")
            if SPEC_LIKE_BODY_RE.search(content):
                violations.append(
                    f"{folder}/{md_file.name}: contains specification markers (R-X.Y / Acceptance criteria); move to specs/"
                )
    assert not violations, "\n".join(violations)


def test_spec_template_exists_and_has_required_sections() -> None:
    """Verify specs/TEMPLATE.md exists and declares every normative ADR-019 section."""
    template_path = SPECS_ROOT / "TEMPLATE.md"
    assert template_path.is_file(), "specs/TEMPLATE.md is missing."
    content = template_path.read_text(encoding="utf-8")
    for heading in REQUIRED_TEMPLATE_SECTIONS:
        assert heading in content, f"specs/TEMPLATE.md is missing required section: {heading}"


def test_repository_specs_comply_with_adr_019() -> None:
    """Validate all active specs in specs/*.md and archived ADR-019 specs in specs/archive/*.md."""
    if not SPECS_ROOT.is_dir():
        pytest.skip("specs/ directory does not exist.")
    all_errors = validate_specs_directory(SPECS_ROOT, wiki_root=WIKI_ROOT, repo_root=REPO_ROOT)
    assert not all_errors, "\n".join(all_errors)


def _sample_spec_markdown(
    *,
    spec_id: str = "SPEC-013",
    status: str = "approved",
    related_wiki: str = "features/existing.md",
    target_wiki: str = "features/new-manual.md",
    open_q_checked: bool = True,
    test_ref: str = "TBD",
    checklist_checked: bool = False,
) -> str:
    q_box = "x" if open_q_checked else " "
    c_box = "x" if checklist_checked else " "
    return (
        "---\n"
        f"spec_id: {spec_id}\n"
        "title: Sample phase feature\n"
        "target_version: v0.14.0\n"
        f"status: {status}\n"
        "owner: maintainer\n"
        "last_updated: 2026-11-21\n"
        "related_wiki:\n"
        f"  - {related_wiki}\n"
        "target_wiki:\n"
        f"  - {target_wiki}\n"
        "---\n\n"
        f"# {spec_id} — Sample phase feature\n\n"
        "## Open questions\n\n"
        f"- [{q_box}] **Q-1**: design choice resolved\n\n"
        "## Requirements (EARS)\n\n"
        "- **R-1.1**: WHEN invoked, THE system SHALL emit deterministic output.\n"
        "- **R-1.2**: IF input is invalid, THEN THE system SHALL exit with code 2.\n\n"
        "## Acceptance criteria (Given / When / Then)\n\n"
        "### AC-1 — Happy path\n"
        "- **Verifies**: `R-1.1`\n"
        "- **Method**: `test`\n"
        f"- **Test ref**: `{test_ref}`\n"
        "- **Given**: valid repo\n"
        "- **When**: command runs\n"
        "- **Then**: deterministic output\n\n"
        "### AC-2 — Invalid input\n"
        "- **Verifies**: `R-1.2`\n"
        "- **Method**: `inspection`\n"
        f"- **Test ref**: `{test_ref}`\n"
        "- **Given**: invalid input\n"
        "- **When**: command runs\n"
        "- **Then**: exit code 2\n\n"
        "## Wiki impact map\n\n"
        "| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |\n"
        "|---|---|---|\n"
        f"| `src/brain79/core/sample.py` | `{target_wiki}` | `create` |\n\n"
        "## Wiki distillation checklist (post-implementation)\n\n"
        f"- [{c_box}] Execute every row in `## Wiki impact map`.\n"
    )


def test_validate_spec_file_accepts_valid_active_and_implemented_specs(tmp_path: Path) -> None:
    """Positive tests: valid active approved spec and valid archived implemented spec both pass cleanly."""
    wiki = tmp_path / ".brain-79"
    (wiki / "features").mkdir(parents=True)
    (wiki / "features" / "existing.md").write_text("# Existing\n", encoding="utf-8")

    # 1. Active approved spec (target_wiki not yet created, Test ref still TBD)
    active_spec = tmp_path / "phase-13-sample.md"
    active_spec.write_text(_sample_spec_markdown(status="approved"), encoding="utf-8")
    assert validate_spec_file(active_spec, wiki_root=wiki, repo_root=tmp_path, is_archived=False) == []

    # 2. Archived implemented spec (target_wiki created, test file exists, checklist checked)
    (wiki / "features" / "new-manual.md").write_text("# New manual\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_sample.py").write_text("def test_ok(): pass\n", encoding="utf-8")

    impl_spec = tmp_path / "2026-11-adhoc-sample.md"
    impl_spec.write_text(
        _sample_spec_markdown(
            spec_id="SPEC-202611-adhoc-sample",
            status="implemented",
            test_ref="tests/test_sample.py::test_ok",
            checklist_checked=True,
        ),
        encoding="utf-8",
    )
    assert validate_spec_file(impl_spec, wiki_root=wiki, repo_root=tmp_path, is_archived=True) == []

    # 3. Archived implemented spec79 schema-2 spec: no ADR-019 legacy fields
    # (related_wiki/target_wiki, R-X.Y, distillation checklist); Verifies cites C-n.
    # Fixture gains only the dossier field/file required by C-23/C-26 (C-36).
    schema2_dossier = (
        tmp_path / "specs" / "archive" / "2026-11-schema2-sample" / "evidence" / "dossier.md"
    )
    schema2_dossier.parent.mkdir(parents=True)
    schema2_dossier.write_text("# Dossier\n", encoding="utf-8")
    schema2_spec = tmp_path / "2026-11-schema2-sample.md"
    schema2_spec.write_text(
        "---\n"
        "spec_schema: 2\n"
        "spec_id: SPEC-202611-schema2-sample\n"
        "title: Schema-2 sample\n"
        "status: implemented\n"
        "owner: maintainer\n"
        "last_updated: 2026-11-21\n"
        "dossier: specs/archive/2026-11-schema2-sample/evidence/dossier.md\n"
        "frozen_sha256: abc123\n"
        "---\n\n"
        "## Behavioral contract\n\n"
        "- **C-1**: WHEN invoked, THE system SHALL emit deterministic output.\n\n"
        "## Acceptance criteria (Given / When / Then)\n\n"
        "### AC-1 — Happy path\n"
        "- **Verifies**: C-1\n"
        "- **Method**: `inspection`\n"
        "- **Test ref**: `inspection`\n",
        encoding="utf-8",
    )
    assert validate_spec_file(schema2_spec, wiki_root=wiki, repo_root=tmp_path, is_archived=True) == []


def test_validate_spec_file_catches_negative_cases(tmp_path: Path) -> None:
    """Negative tests: missing related_wiki, open questions, broken R<->AC, naming mismatch, and incomplete closure."""
    wiki = tmp_path / ".brain-79"
    (wiki / "features").mkdir(parents=True)
    (wiki / "features" / "existing.md").write_text("# Existing\n", encoding="utf-8")

    # Case A: active spec with structural, traceability, and naming violations
    bad_spec = tmp_path / "phase-99-broken.md"
    bad_spec.write_text(
        "---\n"
        "spec_id: SPEC-123\n"
        "title: Broken spec\n"
        "status: approved\n"
        "owner: tester\n"
        "last_updated: 2026-11-21\n"
        "related_wiki:\n"
        "  - features/nonexistent.md\n"
        "---\n\n"
        "# SPEC-123 — Broken spec\n\n"
        "## Open questions\n\n"
        "- [ ] **Q-1**: still open\n\n"
        "## Requirements (EARS)\n\n"
        "- **R-1.1**: WHEN X, THE Y SHALL Z.\n"
        "- **R-1.2**: IF A, THEN THE B SHALL C.\n\n"
        "## Acceptance criteria (Given / When / Then)\n\n"
        "### AC-1 — Bad link\n"
        "- **Verifies**: `R-9.9`\n"
        "- **Method**: `magic`\n"
        "- **Given**: g\n"
        "- **When**: w\n"
        "- **Then**: t\n",
        encoding="utf-8",
    )
    errors_a = "\n".join(validate_spec_file(bad_spec, wiki_root=wiki, repo_root=tmp_path, is_archived=False))
    assert "does not match phase filename" in errors_a
    assert "does not exist" in errors_a
    assert "unresolved '- [ ]'" in errors_a
    assert "unknown requirement 'R-9.9'" in errors_a
    assert "must declare '- **Method**:'" in errors_a
    assert "not covered by any AC" in errors_a

    # Case B: implemented spec skipping distillation, Test ref, and target_wiki creation
    unclosed_spec = tmp_path / "phase-14-unclosed.md"
    unclosed_spec.write_text(
        _sample_spec_markdown(
            spec_id="SPEC-014",
            status="implemented",
            test_ref="TBD",
            checklist_checked=False,
        ),
        encoding="utf-8",
    )
    errors_b = "\n".join(validate_spec_file(unclosed_spec, wiki_root=wiki, repo_root=tmp_path, is_archived=True))
    assert "unresolved Test ref" in errors_b
    assert "unchecked '- [ ]' items in ## Wiki distillation checklist" in errors_b
    assert "target_wiki 'features/new-manual.md' does not exist" in errors_b
    assert "Wiki impact map target 'features/new-manual.md' does not exist" in errors_b

    # Case C: implemented spec with empty target_wiki (attempting to bypass distillation)
    empty_target_spec = tmp_path / "phase-15-empty-target.md"
    empty_target_spec.write_text(
        _sample_spec_markdown(
            spec_id="SPEC-015",
            status="implemented",
            target_wiki="",
            test_ref="tests/test_ok.py::test_x",
            checklist_checked=True,
        ).replace("target_wiki:\n  - \n", "target_wiki: []\n"),
        encoding="utf-8",
    )
    errors_c = "\n".join(validate_spec_file(empty_target_spec, wiki_root=wiki, repo_root=tmp_path, is_archived=True))
    assert "must declare at least one target_wiki entry" in errors_c


def test_validate_specs_directory_detects_duplicates_and_illegal_subdirs(tmp_path: Path) -> None:
    """Detect duplicate spec_id collisions and unauthorized subdirectories under specs/."""
    wiki = tmp_path / ".brain-79"
    (wiki / "features").mkdir(parents=True)
    (wiki / "features" / "existing.md").write_text("# Existing\n", encoding="utf-8")
    specs = tmp_path / "specs"
    (specs / "archive").mkdir(parents=True)
    (specs / "drafts").mkdir(parents=True)

    (specs / "phase-13-first.md").write_text(_sample_spec_markdown(spec_id="SPEC-013", status="draft"), encoding="utf-8")
    (specs / "archive" / "phase-13-second.md").write_text(
        _sample_spec_markdown(spec_id="SPEC-013", status="abandoned"), encoding="utf-8"
    )
    # spec79 closure bundle beside its spec: only its evidence/ subtree is allowed;
    # an archive subdirectory without a sibling spec file stays rejected.
    (specs / "archive" / "orphan-bundle").mkdir(parents=True)
    (specs / "archive" / "2026-11-bundle-sample.md").write_text(
        _sample_spec_markdown(spec_id="SPEC-202611-bundle-sample", status="abandoned"), encoding="utf-8"
    )
    bundle_dir = specs / "archive" / "2026-11-bundle-sample"
    (bundle_dir / "evidence").mkdir(parents=True)
    (bundle_dir / "evidence" / "dossier.md").write_text("# Dossier\n", encoding="utf-8")
    (bundle_dir / "stray.txt").write_text("stray\n", encoding="utf-8")

    errors = "\n".join(validate_specs_directory(specs, wiki_root=wiki, repo_root=tmp_path))
    assert "Duplicate spec_id 'SPEC-013'" in errors
    assert "Unexpected subdirectory 'specs/drafts/'" in errors
    assert "Unexpected subdirectory 'specs/archive/orphan-bundle/'" in errors
    assert "Unexpected subdirectory 'specs/archive/2026-11-bundle-sample/'" not in errors
    assert "only its 'evidence/' subtree is allowed" in errors


def test_pattern_targets_specs_catches_relative_hidden_and_broad_globs() -> None:
    """Verify _pattern_targets_specs catches ./specs/, .brain-79/specs/, and broad **/*.md globs."""
    ws_index = WorkspaceIndex.build(REPO_ROOT, WIKI_ROOT)
    for forbidden in ("specs", "specs/*.md", "./specs/phase-13.md", ".brain-79/specs/foo.md", "**/*.md"):
        assert _pattern_targets_specs(forbidden, ws_index), f"Expected forbidden pattern: {forbidden}"
    for allowed in ("src/brain79/core/*.py", ".brain-79/features/*.md", "README.md"):
        assert not _pattern_targets_specs(allowed, ws_index), f"Unexpected match for safe pattern: {allowed}"


def _schema2_spec_markdown(*, spec_id: str, status: str, dossier: str | None) -> str:
    """Build a minimal valid spec79 schema-2 spec; dossier=None omits the field."""
    dossier_line = f"dossier: {dossier}\n" if dossier is not None else ""
    return (
        "---\n"
        "spec_schema: 2\n"
        f"spec_id: {spec_id}\n"
        "title: Schema-2 governance sample\n"
        f"status: {status}\n"
        "owner: maintainer\n"
        "last_updated: 2026-11-21\n"
        f"{dossier_line}"
        "frozen_sha256: abc123\n"
        "---\n\n"
        "## Behavioral contract\n\n"
        "- **C-1**: WHEN invoked, THE system SHALL emit deterministic output.\n\n"
        "## Acceptance criteria (Given / When / Then)\n\n"
        "### AC-1 — Happy path\n"
        "- **Verifies**: C-1\n"
        "- **Method**: `inspection`\n"
        "- **Test ref**: `inspection`\n"
    )


def _tmp_wiki(tmp_path: Path) -> Path:
    wiki = tmp_path / ".brain-79"
    (wiki / "features").mkdir(parents=True)
    (wiki / "features" / "existing.md").write_text("# Existing\n", encoding="utf-8")
    return wiki


@pytest.mark.parametrize("status", ["draft", "approved", "in_progress"])
def test_governance_allows_evidence_dir_for_active_schema2_spec(tmp_path: Path, status: str) -> None:
    """A matched specs/evidence/<stem>/ directory for an active schema-2 spec is accepted."""
    wiki = _tmp_wiki(tmp_path)
    specs = tmp_path / "specs"
    (specs / "evidence" / "2026-11-evidence-sample").mkdir(parents=True)
    (specs / "evidence" / "2026-11-evidence-sample" / "dossier.md").write_text("# Dossier\n", encoding="utf-8")
    (specs / "2026-11-evidence-sample.md").write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-evidence-sample",
            status=status,
            dossier="specs/evidence/2026-11-evidence-sample/dossier.md",
        ),
        encoding="utf-8",
    )
    assert validate_specs_directory(specs, wiki_root=wiki, repo_root=tmp_path) == []


def test_governance_rejects_orphan_evidence_dir(tmp_path: Path) -> None:
    """An evidence child matching no active spec is reported by name."""
    wiki = _tmp_wiki(tmp_path)
    specs = tmp_path / "specs"
    (specs / "evidence" / "orphan-dir").mkdir(parents=True)
    errors = validate_specs_directory(specs, wiki_root=wiki, repo_root=tmp_path)
    assert any("specs/evidence/orphan-dir" in e for e in errors), errors


def test_governance_rejects_stray_file_under_evidence(tmp_path: Path) -> None:
    """A regular file directly under specs/evidence/ is reported by name."""
    wiki = _tmp_wiki(tmp_path)
    specs = tmp_path / "specs"
    (specs / "evidence").mkdir(parents=True)
    (specs / "evidence" / "loose.txt").write_text("stray\n", encoding="utf-8")
    errors = validate_specs_directory(specs, wiki_root=wiki, repo_root=tmp_path)
    assert any("specs/evidence/loose.txt" in e for e in errors), errors


def test_governance_requires_active_schema2_dossier_file(tmp_path: Path) -> None:
    """An active schema-2 spec whose dossier file is absent fails; creating it clears the error."""
    wiki = _tmp_wiki(tmp_path)
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="approved",
            dossier="specs/evidence/2026-11-dossier-sample/dossier.md",
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=False)
    assert any("2026-11-dossier-sample.md" in e for e in errors), errors
    dossier_file = tmp_path / "specs" / "evidence" / "2026-11-dossier-sample" / "dossier.md"
    dossier_file.parent.mkdir(parents=True)
    dossier_file.write_text("# Dossier\n", encoding="utf-8")
    assert validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=False) == []


def test_governance_rejects_missing_dossier_field(tmp_path: Path) -> None:
    """An active schema-2 spec without a dossier field fails naming the spec."""
    wiki = _tmp_wiki(tmp_path)
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="approved",
            dossier=None,
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=False)
    assert any("2026-11-dossier-sample.md" in e and "dossier" in e for e in errors), errors


def test_governance_rejects_wrong_active_dossier_path(tmp_path: Path) -> None:
    """An active schema-2 spec declaring a wrong dossier path fails even when that file exists."""
    wiki = _tmp_wiki(tmp_path)
    wrong_file = tmp_path / "specs" / "evidence" / "elsewhere" / "dossier.md"
    wrong_file.parent.mkdir(parents=True)
    wrong_file.write_text("# Dossier\n", encoding="utf-8")
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="approved",
            dossier="specs/evidence/elsewhere/dossier.md",
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=False)
    assert any("2026-11-dossier-sample.md" in e and "dossier" in e for e in errors), errors


def test_governance_rejects_wrong_archived_dossier_path(tmp_path: Path) -> None:
    """An archived schema-2 spec declaring a wrong dossier path fails even when that file exists."""
    wiki = _tmp_wiki(tmp_path)
    wrong_file = tmp_path / "specs" / "evidence" / "2026-11-dossier-sample" / "dossier.md"
    wrong_file.parent.mkdir(parents=True)
    wrong_file.write_text("# Dossier\n", encoding="utf-8")
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="implemented",
            dossier="specs/evidence/2026-11-dossier-sample/dossier.md",
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=True)
    assert any("2026-11-dossier-sample.md" in e and "dossier" in e for e in errors), errors


def test_governance_rejects_missing_archived_dossier_file(tmp_path: Path) -> None:
    """An archived schema-2 spec declaring the archive dossier path fails while that file is absent."""
    wiki = _tmp_wiki(tmp_path)
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="implemented",
            dossier="specs/archive/2026-11-dossier-sample/evidence/dossier.md",
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=True)
    assert any("2026-11-dossier-sample.md" in e and "dossier" in e for e in errors), errors


def test_governance_rejects_evidence_path_not_directory(tmp_path: Path) -> None:
    """A regular file at specs/evidence or specs/archive is reported naming that path."""
    wiki = _tmp_wiki(tmp_path)
    specs_evidence_file = tmp_path / "tree-evidence" / "specs"
    specs_evidence_file.mkdir(parents=True)
    (specs_evidence_file / "evidence").write_text("not a directory\n", encoding="utf-8")
    errors_evidence = validate_specs_directory(specs_evidence_file, wiki_root=wiki, repo_root=tmp_path)
    assert any("specs/evidence" in e for e in errors_evidence), errors_evidence

    specs_archive_file = tmp_path / "tree-archive" / "specs"
    specs_archive_file.mkdir(parents=True)
    (specs_archive_file / "archive").write_text("not a directory\n", encoding="utf-8")
    errors_archive = validate_specs_directory(specs_archive_file, wiki_root=wiki, repo_root=tmp_path)
    assert any("specs/archive" in e for e in errors_archive), errors_archive


def test_governance_docstrings_name_amended_contract() -> None:
    """Module and validate_spec_file docstrings name ADR-019 as amended by ADR-026."""
    assert "ADR-019 as amended by ADR-026" in (__doc__ or "")
    assert "ADR-019 as amended by ADR-026" in (validate_spec_file.__doc__ or "")


def test_governance_top_level_rejection_message_names_permitted_set(tmp_path: Path) -> None:
    """The top-level subdirectory rejection names the path and the permitted set."""
    wiki = _tmp_wiki(tmp_path)
    specs = tmp_path / "specs"
    (specs / "drafts").mkdir(parents=True)
    errors = "\n".join(validate_specs_directory(specs, wiki_root=wiki, repo_root=tmp_path))
    assert "specs/drafts/" in errors
    assert "specs/archive/" in errors
    assert "specs/evidence/" in errors
    assert "specs/archive/legacy/" in errors


@pytest.mark.parametrize(
    "dossier_value",
    ['""', '"   "', "null", "[specs/evidence/2026-11-dossier-sample/dossier.md]"],
)
def test_governance_rejects_non_string_dossier_values(tmp_path: Path, dossier_value: str) -> None:
    """Empty, whitespace, null, and list dossier values are rejected naming the spec."""
    wiki = _tmp_wiki(tmp_path)
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="approved",
            dossier=dossier_value,
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=False)
    assert any("2026-11-dossier-sample.md" in e and "dossier" in e for e in errors), errors


@pytest.mark.parametrize("path_kind", ["dot_slash", "absolute"])
def test_governance_rejects_nonliteral_dossier_paths(tmp_path: Path, path_kind: str) -> None:
    """./-prefixed and absolute dossier paths are rejected even when they resolve correctly."""
    wiki = _tmp_wiki(tmp_path)
    dossier_file = tmp_path / "specs" / "evidence" / "2026-11-dossier-sample" / "dossier.md"
    dossier_file.parent.mkdir(parents=True)
    dossier_file.write_text("# Dossier\n", encoding="utf-8")
    dossier_value = (
        "./specs/evidence/2026-11-dossier-sample/dossier.md"
        if path_kind == "dot_slash"
        else str(dossier_file)
    )
    spec_path = tmp_path / "2026-11-dossier-sample.md"
    spec_path.write_text(
        _schema2_spec_markdown(
            spec_id="SPEC-202611-dossier-sample",
            status="approved",
            dossier=dossier_value,
        ),
        encoding="utf-8",
    )
    errors = validate_spec_file(spec_path, wiki_root=wiki, repo_root=tmp_path, is_archived=False)
    assert any("2026-11-dossier-sample.md" in e and "dossier" in e for e in errors), errors
