"""Dev/gate test tiering tests: selection logic and protocol surfaces."""

from __future__ import annotations

import fnmatch
from pathlib import Path

from scripts.test_tiering import (
    DEV_MARKER_EXPR,
    GATE_FILE_PATTERNS,
    GATE_MARKERS,
    dev_files,
    discover_test_files,
    gate_files,
    gate_reason,
    is_gate_path,
    tests_for_changed as _tests_for_changed,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

# Every gate-tier file pattern must resolve to at least one real file.
EXPECTED_GATE_FILES = {
    "tests/test_chaos_and_fuzzing.py",
    "tests/test_battle_gauntlet.py",
    "tests/test_phase22_perf_budgets.py",
    "tests/test_scale_concurrency.py",
    "tests/test_scale_evaluator_and_cli.py",
    "tests/test_scale_generator.py",
    "tests/test_scale_metrics.py",
    "tests/test_scale_retrieval.py",
    "tests/test_e2e_smoke_runner.py",
    "tests/test_cross_platform_and_locks.py",
}

TIER_TOKENS = [
    "scripts/dev-test.sh",
    "scripts/gate-test.sh",
    "stage-candidate-final",
    "meta-review",
    "chaos/battle/scale/perf",
]
TEMPLATE_SURFACES = [
    "src/brain79/templates/SCHEMA.md",
    "src/brain79/templates/SCHEMA_GENERAL.md",
    "src/brain79/templates/AGENTS.md",
    "src/brain79/templates/HARNESS_COMPACT.md",
    "src/brain79/templates/SKILL.md",
    ".brain-79/SCHEMA.md",
    "specs/TEMPLATE.md",
]


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


def test_gate_classification_covers_every_heavy_category() -> None:
    all_tests = discover_test_files(REPO_ROOT)
    gates = set(gate_files(all_tests))
    assert EXPECTED_GATE_FILES <= gates, f"missing gate files: {EXPECTED_GATE_FILES - gates}"
    for pattern in GATE_FILE_PATTERNS:
        assert any(fnmatch.fnmatchcase(rel, pattern) for rel in all_tests), pattern
    # gate selection includes them; dev selection excludes every one
    devs = set(dev_files(all_tests))
    assert gates.isdisjoint(devs)
    assert EXPECTED_GATE_FILES.isdisjoint(devs)
    for rel in EXPECTED_GATE_FILES:
        assert is_gate_path(rel)
        assert gate_reason(rel), rel
    assert "chaos" in GATE_MARKERS
    assert "gauntlet" in GATE_MARKERS
    assert "perf" in GATE_MARKERS
    assert DEV_MARKER_EXPR == "not chaos and not gauntlet and not perf"



def test_dev_selection_excludes_gate_files_and_nodes() -> None:
    selected, excluded = _tests_for_changed(
        ["tests/test_chaos_and_fuzzing.py", "tests/test_lint.py"],
        REPO_ROOT,
    )
    assert "tests/test_lint.py" in selected
    assert "tests/test_chaos_and_fuzzing.py" in excluded
    assert all(not is_gate_path(s) for s in selected)

    selected, excluded = _tests_for_changed(
        ["tests/test_battle_gauntlet.py::test_archetype_1_dirty_polyglot_monorepo"],
        REPO_ROOT,
    )
    assert selected == []
    assert "tests/test_battle_gauntlet.py" in excluded


def test_changed_source_maps_to_importing_dev_tests() -> None:
    selected, _excluded = _tests_for_changed(["src/brain79/core/lint.py"], REPO_ROOT)
    assert "tests/test_lint.py" in selected
    assert all(not is_gate_path(s) for s in selected)


def test_changed_template_maps_to_referencing_dev_tests() -> None:
    selected, _excluded = _tests_for_changed(
        ["src/brain79/templates/SCHEMA.md"], REPO_ROOT
    )
    assert "tests/test_generator_process_rules.py" in selected
    assert "tests/test_test_tiering.py" in selected
    assert all(not is_gate_path(s) for s in selected)


def test_empty_change_list_selects_full_dev_tier() -> None:
    selected, excluded = _tests_for_changed([], REPO_ROOT)
    all_tests = discover_test_files(REPO_ROOT)
    assert set(selected) == set(dev_files(all_tests))
    assert set(excluded) == set(gate_files(all_tests))
    assert set(selected).isdisjoint(gate_files(all_tests))


def test_tier_rule_present_in_every_protocol_surface() -> None:
    for rel in TEMPLATE_SURFACES:
        text = _read(rel)
        for token in TIER_TOKENS:
            assert token in text, f"{token!r} missing from {rel}"
    for rel in TEMPLATE_SURFACES[:-1]:
        assert "Test tiers" in _read(rel), f"no test-tiers section in {rel}"
    assert "Verification gate" in _read("specs/TEMPLATE.md")


def test_tier_rule_present_in_generated_blocks() -> None:
    from brain79 import __version__
    from brain79.core.harnesses._delimited import (
        extract_delimited_block,
        render_compact_harness_block,
    )

    agents_rendered = _read("src/brain79/templates/AGENTS.md").replace(
        "{{VERSION}}", __version__
    )
    generated = {
        "AGENTS.md": extract_delimited_block(agents_rendered),
        "CLAUDE.md": render_compact_harness_block(),
        ".cursor/rules/brain79.mdc": render_compact_harness_block(),
        ".github/copilot-instructions.md": render_compact_harness_block(),
    }
    for rel, expected_block in generated.items():
        block = extract_delimited_block(_read(rel))
        assert block == expected_block, f"managed block in {rel} differs from template"
        for token in TIER_TOKENS:
            assert token in block, f"{token!r} missing from generated block {rel}"
    skill_expected = _read("src/brain79/templates/SKILL.md").replace(
        "{{VERSION}}", __version__
    )
    assert _read(".agents/plugins/brain79/skills/brain79-wiki/SKILL.md") == skill_expected


def test_shell_scripts_share_python_selection_and_gate_feeds_totals() -> None:
    dev = _read("scripts/dev-test.sh")
    assert "scripts.test_tiering" in dev
    assert "not chaos and not gauntlet and not perf" in dev
    assert "EXCLUDED" in dev
    gate = _read("scripts/gate-test.sh")
    assert "uv run pytest -q" in gate
    assert "scripts/check_test_totals.sh" in gate
    assert '"$capture_file"' in gate
    pyproject = _read("pyproject.toml")
    assert '"gate:' in pyproject
    for marker in GATE_MARKERS:
        assert f'"{marker}:' in pyproject
