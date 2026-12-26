"""Red-first regression tests for SPEC-202612-e7-residual-remediation Stage 1 (R1, R4, R6, R7)."""

import os
import re
import subprocess
import sys
from pathlib import Path


FIXED_COMMIT_DATE = "2026-12-23 12:00:00 +0000"
FIXED_COMMIT_DAY = "2026-12-23"


def _run_cli(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "brain79", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _git(proj: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(proj), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _set_enforcement(wiki_root: Path, tier: str) -> None:
    from brain79.core.frontmatter import clear_schema_cache

    schema_path = wiki_root / "SCHEMA.md"
    text = schema_path.read_text(encoding="utf-8")
    schema_path.write_text(
        "\n".join(
            f"enforcement: {tier}" if ln.strip().startswith("enforcement:") else ln
            for ln in text.splitlines()
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    clear_schema_cache()


def _make_r1_fixture(proj: Path, last_updated: str) -> tuple[Path, Path]:
    from brain79.core.init_project import init_project
    from brain79.core.navigation import regenerate_index_navigation

    init_project(proj, auto_git_init=False, install_git_hooks_flag=False, enforcement="strict")
    wiki_root = proj / ".brain-79"
    # Remove the seeded lock so the fallback last_updated timestamp rule governs this fixture.
    (wiki_root / "drift.lock").unlink()
    src_dir = proj / "src"
    src_dir.mkdir(exist_ok=True)
    (src_dir / "r1_governed_target.py").write_text("VALUE = 1\n", encoding="utf-8")
    feat_dir = wiki_root / "features"
    feat_dir.mkdir(exist_ok=True)
    (feat_dir / "r1_governance.md").write_text(
        "---\n"
        "type: feature\n"
        "summary: govern R1 scratch target\n"
        "status: shipped\n"
        "version: 0.1.0\n"
        "applies_to:\n"
        "  - src/r1_governed_target.py\n"
        f"last_updated: {last_updated}\n"
        "---\n\n"
        "# Feature — R1 governance\n\n"
        "## Overview\n\n"
        "Governs the scratch source target.\n\n"
        "[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["GIT_AUTHOR_DATE"] = FIXED_COMMIT_DATE
    env["GIT_COMMITTER_DATE"] = FIXED_COMMIT_DATE
    assert _git(proj, "init", "-q", env=env).returncode == 0
    assert _git(proj, "config", "user.email", "r1@example.com", env=env).returncode == 0
    assert _git(proj, "config", "user.name", "R1 Fixture", env=env).returncode == 0
    assert _git(proj, "add", "-A", env=env).returncode == 0
    assert _git(proj, "commit", "-q", "-m", "seed r1 fixture", env=env).returncode == 0
    regenerate_index_navigation(wiki_root, rebuild=True)
    assert _git(proj, "add", "-A", env=env).returncode == 0
    assert _git(proj, "commit", "-q", "-m", "index r1 fixture", env=env).returncode == 0
    return proj, wiki_root


def test_r1_strict_drift_exit_parity(tmp_path: Path) -> None:
    """AC-1: strict lint and ci-check agree on drift exit; info retained in other tiers."""
    from brain79.core.frontmatter import clear_schema_cache
    from brain79.core.lint import collect_wiki_lint_results

    drifted, w_root = _make_r1_fixture(tmp_path / "drifted", "2020-01-01")
    file_date = _git(drifted, "log", "-1", "--format=%cs", "--", "src/r1_governed_target.py").stdout.strip()
    assert file_date == FIXED_COMMIT_DAY
    assert file_date > "2020-01-01"

    lint_res = collect_wiki_lint_results(w_root)
    drift_issues = [i for i in lint_res.org_issues if i.rule == "documentation_drift_suspected"]
    assert drift_issues
    assert all(i.severity == "error" for i in drift_issues)
    assert lint_res.status == "CRITICAL"

    lint_proc = _run_cli(drifted, "lint", "--strict")
    ci_proc = _run_cli(drifted, "ci-check", "--enforcement", "strict")
    assert lint_proc.returncode != 0
    assert lint_proc.returncode == ci_proc.returncode
    assert "[Status: CRITICAL]" in lint_proc.stdout

    plain_proc = _run_cli(drifted, "lint")
    assert plain_proc.returncode == 0

    for tier in ("balanced", "advisory"):
        _set_enforcement(w_root, tier)
        tier_res = collect_wiki_lint_results(w_root)
        tier_drifts = [i for i in tier_res.org_issues if i.rule == "documentation_drift_suspected"]
        assert tier_drifts
        assert all(i.severity == "info" for i in tier_drifts)
        assert tier_res.status != "CRITICAL"
    clear_schema_cache()

    clean, clean_wiki = _make_r1_fixture(tmp_path / "clean", file_date)
    clean_lint = _run_cli(clean, "lint", "--strict")
    clean_ci = _run_cli(clean, "ci-check", "--enforcement", "strict")
    assert clean_lint.returncode == 0, clean_lint.stdout + clean_lint.stderr
    assert clean_ci.returncode == 0, clean_ci.stdout + clean_ci.stderr
    assert not [i for i in collect_wiki_lint_results(clean_wiki).org_issues if i.rule == "documentation_drift_suspected"]


def _feature_version_article(name: str, version: str) -> str:
    return (
        "---\n"
        "type: feature\n"
        f"summary: version bound fixture {name}\n"
        "status: shipped\n"
        f"version: {version}\n"
        "last_updated: 2026-12-23\n"
        "---\n\n"
        f"# Feature — {name}\n\n"
        "## Overview\n\n"
        "Fixture body.\n\n"
        "[← Back to Index](../INDEX.md)\n"
    )


def test_r4_feature_version_enforcement(tmp_path: Path) -> None:
    """AC-2: feature versions must be semver and not exceed the package version."""
    from brain79.core.lint import collect_wiki_lint_results
    from brain79.core.lint_organizational import check_feature_version_bound

    proj = tmp_path / "r4proj"
    pkg = proj / "src" / "brain79"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text('__version__ = "0.23.0"\n', encoding="utf-8")
    w_root = proj / ".brain-79"
    feat_dir = w_root / "features"
    feat_dir.mkdir(parents=True)

    cases = {
        "too_high.md": "9.9.9",
        "next_minor.md": "0.24.0",
        "two_parts.md": "1.2",
        "prefixed.md": "v1.2.3",
        "prerelease.md": "1.2.3-beta",
        "at_package.md": "0.23.0",
        "older.md": "0.8.0",
    }
    for name, version in cases.items():
        (feat_dir / name).write_text(_feature_version_article(name[:-3], version), encoding="utf-8")

    (w_root / "changelog").mkdir()
    (w_root / "changelog" / "history.md").write_text(
        "---\ntype: changelog\nsummary: historical version\nversion: 9.9.9\n"
        "date: 2026-12-23\nlast_updated: 2026-12-23\n---\n\n# Changelog — History\n\nBody.\n\n"
        "[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    (w_root / "decisions").mkdir()
    (w_root / "decisions" / "adr-fixture.md").write_text(
        "---\ntype: decision\nsummary: decision fixture\nstatus: accepted\nversion: 9.9.9\n"
        "date: 2026-12-23\ndeciders:\n  - tester\nlast_updated: 2026-12-23\n---\n\n"
        "# ADR-001 — Fixture\n\n## Status\n\nAccepted\n\n## Context\n\nBody.\n\n"
        "## Decision\n\nBody.\n\n## Consequences\n\nBody.\n\n"
        "[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )

    issues = check_feature_version_bound(w_root)
    by_path = {i.path: (i.rule, i.severity) for i in issues}
    assert by_path == {
        "features/too_high.md": ("feature_version_exceeds_package", "error"),
        "features/next_minor.md": ("feature_version_exceeds_package", "error"),
        "features/two_parts.md": ("feature_version_invalid", "error"),
        "features/prefixed.md": ("feature_version_invalid", "error"),
        "features/prerelease.md": ("feature_version_invalid", "error"),
    }

    lint_res = collect_wiki_lint_results(w_root)
    assert lint_res.status == "CRITICAL"
    assert {i.rule for i in lint_res.org_issues} >= {"feature_version_invalid", "feature_version_exceeds_package"}

    unmarked = tmp_path / "unmarked"
    unmarked_wiki = unmarked / ".brain-79"
    (unmarked_wiki / "features").mkdir(parents=True)
    (unmarked_wiki / "features" / "legacy.md").write_text(
        _feature_version_article("legacy", "9.9.9"), encoding="utf-8"
    )
    assert check_feature_version_bound(unmarked_wiki) == []
    unmarked_rules = {i.rule for i in collect_wiki_lint_results(unmarked_wiki).org_issues}
    assert "feature_version_invalid" not in unmarked_rules
    assert "feature_version_exceeds_package" not in unmarked_rules


def test_r6_midline_scar_and_no_false_positive(tmp_path: Path) -> None:
    """AC-3: mid-line fix-s<k>-c<n> tokens are scarred; evergreen SPEC/Phase prose is not."""
    from brain79.core.lint_organizational import (
        APPEND_ONLY_DISTILLATION_SCAR_PATTERN,
        APPEND_ONLY_DISTILLATION_SCAR_REGEX,
        check_append_only_distillation_scar,
        lint_organizational,
    )

    assert r"\bfix-s\d+-c\d+\b" in APPEND_ONLY_DISTILLATION_SCAR_PATTERN
    scar_line = "- **Status**: open — deferred backlog item, out of scope for `SPEC-021` (recorded by fix-s2-c1 / F-5)."
    assert APPEND_ONLY_DISTILLATION_SCAR_REGEX.search(scar_line)

    w_root = tmp_path / ".brain-79"
    (w_root / "architecture").mkdir(parents=True)
    (w_root / "features").mkdir(parents=True)
    (w_root / "architecture" / "defect-backlog.md").write_text(
        "---\ntype: architecture\nsummary: defect backlog fixture\nstability: stable\n"
        "last_updated: 2026-12-23\n---\n\n# Architecture — Defect backlog\n\n## Overview\n\n"
        f"{scar_line}\n\n[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )
    (w_root / "features" / "evergreen.md").write_text(
        "---\ntype: feature\nsummary: evergreen prose fixture\nstatus: shipped\nversion: 0.1.0\n"
        "last_updated: 2026-12-23\n---\n\n# Feature — Evergreen\n\n## Overview\n\n"
        "This manual follows SPEC-021 and Phase 22 guidance for evergreen prose.\n\n"
        "[← Back to Index](../INDEX.md)\n",
        encoding="utf-8",
    )

    issues = check_append_only_distillation_scar(w_root)
    assert [(i.path, i.rule, i.severity) for i in issues] == [
        ("architecture/defect-backlog.md", "append_only_distillation_scar", "error")
    ]
    assert any(
        i.rule == "append_only_distillation_scar"
        and i.path == "architecture/defect-backlog.md"
        and i.severity == "error"
        for i in lint_organizational(w_root)
    )

    # C-11: the live BUG-013 status line is evergreen without process tokens.
    live_backlog = (Path(__file__).resolve().parent.parent / ".brain-79" / "architecture" / "defect-backlog.md").read_text(encoding="utf-8")
    assert "fix-s2-c1" not in live_backlog
    assert "- **Status**: open — deferred backlog item, out of scope for `SPEC-021`" in live_backlog
    assert "- **Severity**: minor" in live_backlog
    assert "`src/brain79/core/doctor.py`" in live_backlog
    assert "`brain79 doctor` exits 2 in linked worktrees" in live_backlog
    assert "- **Deferred remediation**: resolve the common git directory" in live_backlog
    assert not any(
        APPEND_ONLY_DISTILLATION_SCAR_REGEX.search(line)
        for line in live_backlog.splitlines()
        if not line.strip().startswith("#")
    )


def test_r7_lint_output_english_only(tmp_path: Path) -> None:
    """AC-4: truncation output uses English and lint/ci-check expose no Spanish strings."""
    from brain79.core.init_project import init_project
    from brain79.core.lint import MAX_REPORT_ITEMS, lint_wiki

    proj = tmp_path / "r7proj"
    init_project(proj, auto_git_init=False, install_git_hooks_flag=False, enforcement="strict")
    w_root = proj / ".brain-79"
    index = w_root / "INDEX.md"
    extra_links = []
    for i in range(MAX_REPORT_ITEMS + 5):
        extra_links.append(f"- [Missing {i}](features/missing_{i:02d}.md)\n")
        extra_links.append(f"- [Leak {i}](_raw/sessions/leak_{i:02d}.md)\n")
        (w_root / "features" / f"empty_{i:02d}.md").write_text("", encoding="utf-8")
        (w_root / "features" / f"orphan_{i:02d}.md").write_text(
            "---\ntype: feature\nsummary: orphan fixture\nstatus: shipped\nversion: 0.1.0\n"
            "last_updated: 2026-12-23\n---\n\n# Feature — Orphan\n\n## Overview\n\nBody.\n\n"
            "[← Back to Index](../INDEX.md)\n",
            encoding="utf-8",
        )
    index.write_text(index.read_text(encoding="utf-8") + "".join(extra_links), encoding="utf-8")

    report = lint_wiki(w_root)
    assert len(re.findall(r"\.\.\. and \d+ more", report)) == 4
    assert report.count("... and 5 more") == 3
    for spanish in ("más ocultos", "más", "ocultos"):
        assert spanish not in report

    lint_proc = _run_cli(proj, "lint")
    ci_proc = _run_cli(proj, "ci-check")
    combined = lint_proc.stdout + lint_proc.stderr + ci_proc.stdout + ci_proc.stderr
    for spanish in ("más ocultos", "más", "ocultos"):
        assert spanish not in combined
    assert "... and 5 more" in lint_proc.stdout


REPO_ROOT = Path(__file__).resolve().parent.parent
WIKI_ROOT = REPO_ROOT / ".brain-79"
STAGE_BASE_SHA = "23e6a72"
RESTAMP_DATE = "2026-12-23"
# Post-squash stamp sweep (2026-12-25): the squash merge re-dated article
# history to 2026-12-24, so these manuals were restamped to the sweep commit
# date to restore stamp == last-touching-commit. Same wave pattern as the
# test-tiering union addition below.
POST_SQUASH_STAMP_DATE = "2026-12-25"
POST_SQUASH_STAMPED_PATHS: tuple[str, ...] = (
    ".brain-79/architecture/current-state.md",
    ".brain-79/decisions/INDEX.md",
    ".brain-79/features/cli.md",
    ".brain-79/features/cross-platform-and-lock-isolation.md",
    ".brain-79/features/hot-path-performance.md",
    ".brain-79/features/lifecycle-hooks-and-ci-gate.md",
    ".brain-79/features/mcp-server.md",
    ".brain-79/features/organizational-enforcement.md",
    ".brain-79/features/polyglot-ast-guards-and-stats.md",
    ".brain-79/features/project-upgrade-and-multi-harness-doctor.md",
    ".brain-79/features/session-triage-and-research-persistence.md",
    ".brain-79/features/team-collaboration-and-onboarding.md",
    ".brain-79/features/transitive-drift-and-ripple-guards.md",
    ".brain-79/features/version-governance.md",
    ".brain-79/product/overview.md",
)
# Wiki-commit-sync stamp wave (2026-12-26): the SPEC-202612 S1-S3
# session_commit syncs restamped these articles and section indexes to the
# sync date. Same wave pattern as POST_SQUASH_STAMPED_PATHS above.
STAMP_WAVE_2026_12_26_DATE = "2026-12-26"
STAMP_WAVE_2026_12_26_PATHS: tuple[str, ...] = (
    ".brain-79/INDEX.md",
    ".brain-79/architecture/INDEX.md",
    ".brain-79/architecture/current-state.md",
    ".brain-79/changelog/INDEX.md",
    ".brain-79/features/INDEX.md",
    ".brain-79/features/cross-platform-and-lock-isolation.md",
    ".brain-79/features/lifecycle-hooks-and-ci-gate.md",
    ".brain-79/features/organizational-enforcement.md",
    ".brain-79/features/project-upgrade-and-multi-harness-doctor.md",
    ".brain-79/features/session-triage-and-research-persistence.md",
    ".brain-79/features/transitive-drift-and-ripple-guards.md",
    ".brain-79/features/version-governance.md",
    ".brain-79/product/overview.md",
)


def _expected_stamp_date(rel: str) -> str:
    if rel in STAMP_WAVE_2026_12_26_PATHS:
        return STAMP_WAVE_2026_12_26_DATE
    if rel in POST_SQUASH_STAMPED_PATHS:
        return POST_SQUASH_STAMP_DATE
    return RESTAMP_DATE


LIVING_CLI_LABEL = "23 public CLI commands plus the hidden merge-drift-lock driver (24 WHITELIST entries)"
PINNED_SWEEP_PATHS: tuple[str, ...] = (
    ".brain-79/architecture/defect-backlog.md",
    ".brain-79/architecture/roadmap-industrial-scale.md",
    ".brain-79/decisions/adr-002-immutable-handoffs.md",
    ".brain-79/decisions/adr-003-v3-legacy-status.md",
    ".brain-79/decisions/adr-004-strict-write-validation.md",
    ".brain-79/decisions/adr-005-fence-mask-tracking.md",
    ".brain-79/decisions/adr-006-auto-navigation-and-batch-operations.md",
    ".brain-79/decisions/adr-007-frontmatter-summary-and-backlink-navigation.md",
    ".brain-79/decisions/adr-009-declarative-schema-and-dual-ontologies.md",
    ".brain-79/decisions/adr-010-orient-and-3-signal-context-ranking.md",
    ".brain-79/decisions/adr-011-session-commit-and-batch-reading.md",
    ".brain-79/decisions/adr-014-centralized-locks-and-cross-platform-io.md",
    ".brain-79/decisions/adr-015-sentence-case-first-policy.md",
    ".brain-79/decisions/adr-018-living-manuals-and-temporal-decontamination.md",
    ".brain-79/decisions/adr-022-polyglot-ast-guards-and-context-stats.md",
    ".brain-79/features/polyglot-ast-guards-and-stats.md",
    ".brain-79/topics/distractor-recall-ceiling.md",
    ".brain-79/topics/phase-16-anti-rot-benchmark-results.md",
    ".brain-79/topics/phase-18-scale-benchmark-results.md",
    ".brain-79/topics/v0-13-0-navigation-registry-and-lint-defects.md",
)
PINNED_C4_EDITED_ADRS: tuple[str, ...] = (
    "adr-001-hybrid-cli.md",
    "adr-002-immutable-handoffs.md",
    "adr-003-v3-legacy-status.md",
    "adr-004-strict-write-validation.md",
    "adr-005-fence-mask-tracking.md",
    "adr-006-auto-navigation-and-batch-operations.md",
    "adr-007-frontmatter-summary-and-backlink-navigation.md",
    "adr-008-pure-index-routing-table.md",
    "adr-013-versioning-and-release-governance.md",
    "adr-014-centralized-locks-and-cross-platform-io.md",
    "adr-015-sentence-case-first-policy.md",
    "adr-016-handoff-freshness-and-authority-decay.md",
    "adr-017-semantic-version-calibration-for-pre-ga-maturation.md",
    "adr-018-living-manuals-and-temporal-decontamination.md",
    "adr-019-external-specs-and-requirements-standard.md",
)
RED_FIRST_TEST_NAMES: tuple[str, ...] = (
    "test_r1_strict_drift_exit_parity",
    "test_r4_feature_version_enforcement",
    "test_r6_midline_scar_and_no_false_positive",
    "test_r7_lint_output_english_only",
    "test_r2_adr_h1_canonical_and_index_numeric",
    "test_r3_last_updated_sweep",
    "test_r5_living_cli_label",
    "test_r8_workflow_exclusion_and_provenance",
    "test_s3_frozen_battery_and_provenance",
)


def _has_stage_base() -> bool:
    """Return True iff the stage base commit is available in local git history."""
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "cat-file", "-e", f"{STAGE_BASE_SHA}^{{commit}}"],
        capture_output=True,
    )
    return res.returncode == 0


def _assert_changelog_pointer_stub() -> None:
    """Assert the root CHANGELOG.md pointer stub contract in shallow checkouts."""
    text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "[`.brain-79/changelog/INDEX.md`](.brain-79/changelog/INDEX.md)" in text
    assert "only a pointer" in text
    assert not re.search(r"^## 0\.", text, re.MULTILINE)


def _git_show_base(rel_posix: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"{STAGE_BASE_SHA}:{rel_posix}"],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def _git_date_at_base(rel_posix: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "log", "-1", "--format=%cs", STAGE_BASE_SHA, "--", rel_posix],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def _frontmatter_field(text: str, key: str) -> str | None:
    if not text.startswith("---\n"):
        return None
    fm = text.split("---", 2)[1]
    match = re.search(rf"^{re.escape(key)}:\s*(.*)$", fm, re.MULTILINE)
    return match.group(1).strip() if match else None


def _h1_line(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("# "):
            return line
    return None


def _sweep_at_base() -> list[str]:
    assert len(PINNED_SWEEP_PATHS) == 20
    if not _has_stage_base():
        return list(PINNED_SWEEP_PATHS)
    selected: list[str] = []
    for p in sorted(WIKI_ROOT.rglob("*.md")):
        rel = f".brain-79/{p.relative_to(WIKI_ROOT).as_posix()}"
        parts = p.relative_to(WIKI_ROOT).parts
        if parts[0] in ("_raw", "handoffs", "changelog") or "INDEX" in p.name or p.name == "SCHEMA.md":
            continue
        base_text = _git_show_base(rel)
        last_updated = _frontmatter_field(base_text, "last_updated")
        file_date = _git_date_at_base(rel)
        if last_updated and file_date and file_date > last_updated:
            selected.append(rel)
    assert selected == list(PINNED_SWEEP_PATHS)
    return selected


def test_r2_adr_h1_canonical_and_index_numeric() -> None:
    """AC-5: all 28 ADR H1s use the canonical shape and the decisions index is numeric."""
    adr_files = sorted((WIKI_ROOT / "decisions").glob("adr-*.md"))
    assert len(adr_files) == 28
    canonical_titles: dict[str, str] = {}
    for adr in adr_files:
        num_match = re.match(r"adr-(\d{3})-", adr.name)
        assert num_match is not None, adr.name
        num = num_match.group(1)
        rel = adr.relative_to(REPO_ROOT).as_posix()
        current = adr.read_text(encoding="utf-8")
        h1 = _h1_line(current)
        assert h1 and re.fullmatch(rf"# ADR-{num} — \S.*", h1), (adr.name, h1)
        assert not re.search(
            r"^# (?:Architecture|Handoffs|Migration|Curation|Linter|Navigation|Decision) — ",
            h1,
        )
        assert f"ADR-{num}: " not in h1
        canonical_titles[adr.name] = h1[2:]

        # Required ADR structure and backlink hold in both full and shallow checkouts.
        assert _frontmatter_field(current, "type") == "decision", adr.name
        assert _frontmatter_field(current, "summary"), adr.name
        assert _frontmatter_field(current, "last_updated"), adr.name
        for section in ("## Status", "## Context", "## Decision", "## Consequences"):
            assert section in current, (adr.name, section)
        assert "[← Back to Index](../INDEX.md)" in current, adr.name
        if num == "020":
            assert LIVING_CLI_LABEL in (_frontmatter_field(current, "summary") or "")

        if _has_stage_base():
            base = _git_show_base(rel)
            base_h1 = _h1_line(base)
            assert base_h1 is not None, adr.name
            # Content-loss check: normalize H1, last_updated, and ADR-020's confined
            # summary edit back to base; all other bytes must stay identical.
            normalized = current.replace(h1, base_h1, 1)
            normalized = re.sub(r"^last_updated:.*$", "last_updated: <N>", normalized, count=1, flags=re.MULTILINE)
            base_norm = re.sub(r"^last_updated:.*$", "last_updated: <N>", base, count=1, flags=re.MULTILINE)
            if num == "020":
                normalized = normalized.replace(LIVING_CLI_LABEL, "the 24-command CLI", 1)
            assert normalized == base_norm, adr.name

    index_text = (WIKI_ROOT / "decisions" / "INDEX.md").read_text(encoding="utf-8")
    links = re.findall(r"^- \[([^\]]+)\]\((adr-\d{3}-[^)]+\.md)\)", index_text, re.MULTILINE)
    assert [name for _, name in links] == sorted(adr.name for adr in adr_files)
    assert all(label == canonical_titles[name] for label, name in links)


def test_r3_last_updated_sweep() -> None:
    """AC-6: the 20-article base git-date sweep is restamped and no other article is."""
    sweep = _sweep_at_base()
    assert len(sweep) == 20
    assert ".brain-79/architecture/roadmap-industrial-scale.md" in sweep
    for rel in sweep:
        expected = _expected_stamp_date(rel)
        assert _frontmatter_field((REPO_ROOT / rel).read_text(encoding="utf-8"), "last_updated") == expected, rel

    assert len(PINNED_C4_EDITED_ADRS) == 15
    if _has_stage_base():
        c4_edited = {
            f".brain-79/decisions/{p.name}"
            for p in sorted((WIKI_ROOT / "decisions").glob("adr-*.md"))
            if _h1_line(p.read_text(encoding="utf-8")) != _h1_line(_git_show_base(f".brain-79/decisions/{p.name}"))
        }
        assert sorted(name.removeprefix(".brain-79/decisions/") for name in c4_edited) == list(PINNED_C4_EDITED_ADRS)
    else:
        c4_edited = {f".brain-79/decisions/{name}" for name in PINNED_C4_EDITED_ADRS}
    index_files = {p.relative_to(REPO_ROOT).as_posix() for p in WIKI_ROOT.rglob("INDEX*.md")}
    restamp_union = (
        set(sweep)
        | c4_edited
        | {".brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md", ".brain-79/features/organizational-enforcement.md"}
        | index_files
        # Test-tiering wave: template/pyproject governance restamps at RESTAMP_DATE.
        | {
            ".brain-79/architecture/current-state.md",
            ".brain-79/features/project-upgrade-and-multi-harness-doctor.md",
            ".brain-79/features/version-governance.md",
            ".brain-79/product/overview.md",
        }
        | set(POST_SQUASH_STAMPED_PATHS)
    )
    assert set(sweep) <= restamp_union
    assert index_files <= restamp_union
    assert ".brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md" in restamp_union
    assert ".brain-79/features/organizational-enforcement.md" in restamp_union
    for rel in sorted(restamp_union):
        expected = _expected_stamp_date(rel)
        assert _frontmatter_field((REPO_ROOT / rel).read_text(encoding="utf-8"), "last_updated") == expected, rel
    if _has_stage_base():
        for p in sorted(WIKI_ROOT.rglob("*.md")):
            rel = p.relative_to(REPO_ROOT).as_posix()
            parts = p.relative_to(WIKI_ROOT).parts
            if parts[0] in ("_raw", "handoffs", "changelog") or p.name == "SCHEMA.md":
                continue
            current_lu = _frontmatter_field(p.read_text(encoding="utf-8"), "last_updated")
            base_lu = _frontmatter_field(_git_show_base(rel), "last_updated")
            if current_lu != base_lu:
                assert rel in restamp_union, f"unauthorized last_updated change: {rel}"
        assert _frontmatter_field((WIKI_ROOT / "SCHEMA.md").read_text(encoding="utf-8"), "last_updated") == _frontmatter_field(
            _git_show_base(".brain-79/SCHEMA.md"), "last_updated"
        )
    else:
        assert _frontmatter_field((WIKI_ROOT / "SCHEMA.md").read_text(encoding="utf-8"), "last_updated") == "2026-12-04"


def test_r5_living_cli_label() -> None:
    """AC-7: the living CLI label is corrected without touching historical records."""
    adr020_rel = ".brain-79/decisions/adr-020-focused-mcp-surface-and-cli-superset.md"
    adr020 = (REPO_ROOT / adr020_rel).read_text(encoding="utf-8")
    adr020_summary = _frontmatter_field(adr020, "summary")
    assert adr020_summary is not None
    assert LIVING_CLI_LABEL in adr020_summary
    index_line = next(
        line for line in (WIKI_ROOT / "decisions" / "INDEX.md").read_text(encoding="utf-8").splitlines()
        if "adr-020-focused-mcp-surface-and-cli-superset.md" in line
    )
    assert LIVING_CLI_LABEL in index_line
    for p in WIKI_ROOT.rglob("*.md"):
        assert "24-command CLI" not in p.read_text(encoding="utf-8"), p
    for p in sorted((WIKI_ROOT / "changelog").glob("*.md")):
        if "INDEX" in p.name:
            continue
        text = p.read_text(encoding="utf-8")
        assert _frontmatter_field(text, "type") == "changelog", p
        assert _frontmatter_field(text, "date") and _frontmatter_field(text, "last_updated"), p
        if _has_stage_base():
            rel = p.relative_to(REPO_ROOT).as_posix()
            # Changelog entries added after the E7 stage base (e.g. release
            # entries) have no base blob; the byte-identity contract covers
            # only files that existed at the base.
            probe = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "cat-file", "-e", f"{STAGE_BASE_SHA}:{rel}"],
                capture_output=True,
                text=True,
            )
            if probe.returncode != 0:
                continue
            assert text == _git_show_base(rel), rel
    _assert_changelog_pointer_stub()


def test_r8_workflow_exclusion_and_provenance() -> None:
    """AC-8: workflow exclusion is decidable, documented, and does not touch root CHANGELOG."""
    from brain79.core.drift import WorkspaceIndex
    from brain79.core.frontmatter import load_active_schema
    from brain79.core.lint_organizational import _is_coverage_excluded

    schema = load_active_schema(WIKI_ROOT)
    assert ".github/workflows/**" in schema.coverage_exclude
    assert "benchmarks/anti_rot/fixture/**" in schema.coverage_exclude
    ws = WorkspaceIndex.build(REPO_ROOT, WIKI_ROOT)
    assert _is_coverage_excluded(".github/workflows/ci.yml", schema, ".brain-79", ws, set())

    manual = (WIKI_ROOT / "features" / "organizational-enforcement.md").read_text(encoding="utf-8")
    assert _frontmatter_field(manual, "last_updated") == _expected_stamp_date(".brain-79/features/organizational-enforcement.md")
    exclusion_bullet = next(line for line in manual.splitlines() if "**Coverage exclusions**" in line)
    assert ".github/workflows/**" in exclusion_bullet
    assert "CI runner configuration" in exclusion_bullet
    assert "drift.lock" in exclusion_bullet

    for p in WIKI_ROOT.rglob("*.md"):
        if p.name == "SCHEMA.md":
            continue
        text = p.read_text(encoding="utf-8")
        fm = text.split("---", 2)[1] if text.startswith("---\n") else ""
        assert ".github/workflows/" not in fm, p
    if _has_stage_base():
        assert (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8") == _git_show_base("CHANGELOG.md")
    else:
        _assert_changelog_pointer_stub()


def test_s3_frozen_battery_and_provenance() -> None:
    """AC-9, AC-10, AC-11: S3 provenance, red-first evidence, zero scars, and frozen state."""
    from brain79.core.frontmatter import load_active_schema
    from brain79.core.lint_organizational import APPEND_ONLY_DISTILLATION_SCAR_REGEX
    from brain79.core.validation import _mask_code_fences

    squad = REPO_ROOT / ".squad" / "e7b--residual--remediation-4abc4fd4"
    state_path = squad / "state.md"
    test_source = (REPO_ROOT / "tests" / "test_e7_residual_remediation.py").read_text(encoding="utf-8")
    if state_path.is_file():
        state_text = state_path.read_text(encoding="utf-8")
        assert "opencode-go/hy4-flash" in state_text
        assert "opencode-go/subq-savant-1.4-free" in state_text
        assert "effort `high`" in state_text or "@high" in state_text
        assert "b04a43a5df2fd5036c02223655916fa14273ffe3d9650e04832e9c5df0b9126a" in state_text
        assert "- S3 provenance:" in state_text
        red_s3 = (squad / "logs" / "red-s3.log")
        assert red_s3.is_file()
        red_s3_text = red_s3.read_text(encoding="utf-8")
        assert "test_s3_frozen_battery_and_provenance" in red_s3_text
        assert "failed" in red_s3_text and "EXIT=1" in red_s3_text
    else:
        # Shallow checkout: .squad/ is gitignored, so assert committed provenance.
        dossier_text = (
            REPO_ROOT / "specs" / "evidence" / "2026-12-e7-residual-remediation" / "dossier.md"
        ).read_text(encoding="utf-8")
        assert "opencode-go/hy4-flash" in dossier_text
        assert "opencode-go/subq-savant-1.4-free" in dossier_text
        assert "Amendment 1" in dossier_text
        assert "b04a43a5df2fd5036c02223655916fa14273ffe3d9650e04832e9c5df0b9126a" in dossier_text

    for name in RED_FIRST_TEST_NAMES:
        assert f"def {name}(" in test_source, name

    for log_name, names in (
        ("red-s1.log", ("test_r1_strict_drift_exit_parity", "test_r4_feature_version_enforcement",
                         "test_r6_midline_scar_and_no_false_positive", "test_r7_lint_output_english_only")),
        ("red-s2.log", ("test_r2_adr_h1_canonical_and_index_numeric", "test_r3_last_updated_sweep",
                         "test_r5_living_cli_label", "test_r8_workflow_exclusion_and_provenance")),
    ):
        log_path = squad / "logs" / log_name
        if log_path.is_file():
            log_text = log_path.read_text(encoding="utf-8")
            assert "FAILED tests/test_e7_residual_remediation.py::" in log_text, log_name
            assert any(name in log_text for name in names), log_name
            assert "failed" in log_text and "EXIT=1" in log_text, log_name
        else:
            assert all(f"def {name}(" in test_source for name in names), log_name

    scar_lines = 0
    for p in sorted(WIKI_ROOT.rglob("*.md")):
        rel = p.relative_to(WIKI_ROOT).as_posix()
        if rel.startswith(("_raw/", "handoffs/")) or "INDEX" in p.name or p.name == "SCHEMA.md":
            continue
        body = _mask_code_fences(p.read_text(encoding="utf-8"))
        scar_lines += sum(
            1 for line in body.splitlines()
            if not line.strip().startswith("#") and APPEND_ONLY_DISTILLATION_SCAR_REGEX.search(line)
        )
    assert scar_lines == 0

    assert ".github/workflows/**" in load_active_schema(WIKI_ROOT).coverage_exclude
    if _has_stage_base():
        assert (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8") == _git_show_base("CHANGELOG.md")
    else:
        _assert_changelog_pointer_stub()

    adr_files = sorted((WIKI_ROOT / "decisions").glob("adr-*.md"))
    assert len(adr_files) == 28
    for adr in adr_files:
        num_match = re.match(r"adr-(\d{3})-", adr.name)
        assert num_match is not None, adr.name
        num = num_match.group(1)
        assert re.fullmatch(rf"# ADR-{num} — \S.*", _h1_line(adr.read_text(encoding="utf-8")) or ""), adr.name
    index_links = re.findall(
        r"^- \[[^\]]+\]\((adr-\d{3}-[^)]+\.md)\)",
        (WIKI_ROOT / "decisions" / "INDEX.md").read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert index_links == sorted(adr.name for adr in adr_files)
    adr020_summary = _frontmatter_field(
        (WIKI_ROOT / "decisions" / "adr-020-focused-mcp-surface-and-cli-superset.md").read_text(encoding="utf-8"),
        "summary",
    )
    assert adr020_summary is not None and LIVING_CLI_LABEL in adr020_summary
    assert _frontmatter_field(
        (WIKI_ROOT / "architecture" / "roadmap-industrial-scale.md").read_text(encoding="utf-8"),
        "last_updated",
    ) == RESTAMP_DATE
