"""Bounded retrieval regression tests (SPEC-202612-bounded-retrieval).

C-18: regression cases force the TF-IDF path by monkeypatching
``fts_index.db_path_for`` to a nonexistent path and pin git dirty-path
discovery to ``[]`` so results do not depend on local index/worktree state.
"""

import subprocess
from pathlib import Path

import pytest

from brain79.core import fts_index, git_ops
from brain79.core.context import get_context, rank_context_articles

REPO_WIKI = Path(__file__).resolve().parents[1] / ".brain-79"

SPANISH_MARKERS = (
    "Artículos",
    "No hay",
    "Keywords detectados",
    "No se encontraron",
    "Ranking matemático",
)

# C-17 frozen audit cases: (name, task, paths)
REGRESSION_CASES: list[tuple[str, str | None, list[str] | None]] = [
    ("D1", "Remove the handoff feature and its CLI commands", None),
    ("D2", "Add a polyglot AST guard for public function signatures", None),
    ("D3", "Fix CI check drift gate on a pull request", None),
    ("D4", "Migrate the wiki schema and hierarchical indexes", None),
    (
        "D5",
        "Author an external feature specification with requirements and acceptance criteria",
        None,
    ),
    ("S0b", None, ["src/brain79/core/orient.py"]),
    (
        "S1",
        "nueva regla de lint de cobertura",
        ["src/brain79/core/lint_organizational.py"],
    ),
    (
        "S2",
        "falsos positivos de drift transitivo",
        ["src/brain79/core/drift.py"],
    ),
    ("S3", "exponer nueva herramienta MCP", ["src/brain79/server.py"]),
    (
        "S4",
        "optimizar hot path de orient/context",
        ["src/brain79/core/orient.py", "src/brain79/core/context.py"],
    ),
    (
        "S5",
        "bump de versión y changelog",
        ["src/brain79/__init__.py", "pyproject.toml"],
    ),
    ("S6", "locks en Windows", ["src/brain79/core/locks.py"]),
    (
        "S7",
        "cambiar el schema declarativo",
        ["src/brain79/core/frontmatter.py", ".brain-79/SCHEMA.md"],
    ),
    ("X", "enforce sentence case in documentation headings", None),
]


@pytest.fixture
def pinned_retrieval(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force TF-IDF (C-18) and freeze git dirty discovery to []."""
    monkeypatch.setattr(
        fts_index,
        "db_path_for",
        lambda wiki_root: Path("/nonexistent-bounded-retrieval/fts5.sqlite3"),
    )
    monkeypatch.setattr(
        git_ops, "git_dirty_paths", lambda *args, **kwargs: []
    )


def _rel(ranked: list[tuple[float, Path, list[str]]], wiki_root: Path) -> list[str]:
    return [p.relative_to(wiki_root).as_posix() for _, p, _ in ranked]


def _write_article(wiki_root: Path, rel: str, content: str) -> None:
    path = wiki_root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _synthetic_wiki(tmp_path: Path, name: str) -> Path:
    wiki_root = tmp_path / name / ".brain-79"
    wiki_root.mkdir(parents=True, exist_ok=True)
    (wiki_root / "INDEX.md").write_text("# Index\n\nRouting table.\n", encoding="utf-8")
    (wiki_root / "SCHEMA.md").write_text(
        "profile: software\ntypes: {}\n", encoding="utf-8"
    )
    return wiki_root


def _adr(rel: str, title: str) -> str:
    return (
        "---\n"
        "type: decision\n"
        f"summary: {title} summary\n"
        "status: accepted\n"
        "last_updated: 2026-12-01\n"
        "---\n\n"
        f"# {title}\n\nDecision body.\n"
    )


def _feature(
    title: str,
    *,
    applies_to: list[str],
    related: list[str] | None = None,
    body: str = "Body text.",
) -> str:
    lines = [
        "---",
        "type: feature",
        f"summary: {title} summary",
        "status: shipped",
        "last_updated: 2026-12-01",
        "applies_to:",
        *[f"  - {p}" for p in applies_to],
    ]
    if related:
        lines.append("related:")
        lines.extend(f"  - {r}" for r in related)
    lines.extend(["---", "", f"# {title}", "", body, ""])
    return "\n".join(lines)


# --- AC-1: hard caps (C-1, C-2, C-5, C-9, C-17, C-19) ---


def test_retrieval_caps_bound_total_at_1_2_4_8(pinned_retrieval: None) -> None:
    for name, task, paths in REGRESSION_CASES:
        for cap in (1, 2, 4, 8):
            ranked = rank_context_articles(
                task=task, paths=paths, top_n=cap, wiki_root=REPO_WIKI
            )
            assert len(ranked) <= cap, f"{name} cap={cap}: {len(ranked)} entries"
            if cap == 1:
                assert len(ranked) == 1, f"{name} cap=1: {ranked!r}"
            scores = [score for score, _, _ in ranked]
            assert scores == sorted(scores, reverse=True), (
                f"{name} cap={cap}: non-monotonic scores {scores!r}"
            )


# --- AC-2: weighted, deduplicated expansion (C-6..C-9, C-22) ---


def test_expansion_weighting_formula_and_ceiling(
    pinned_retrieval: None, tmp_path: Path
) -> None:
    # Source score 100.0 (one pattern) -> expansion exactly 25.0.
    wiki_a = _synthetic_wiki(tmp_path, "a")
    _write_article(wiki_a, "decisions/adr-100.md", _adr("decisions/adr-100.md", "ADR 100"))
    _write_article(
        wiki_a,
        "features/source-a.md",
        _feature(
            "Source A",
            applies_to=["src/target.py"],
            related=["decisions/adr-100.md"],
        ),
    )
    ranked_a = rank_context_articles(
        task=None, paths=["src/target.py"], top_n=4, wiki_root=wiki_a
    )
    by_rel_a = {p.relative_to(wiki_a).as_posix(): (s, r) for s, p, r in ranked_a}
    assert by_rel_a["features/source-a.md"][0] == 100.0
    score_a, reasons_a = by_rel_a["decisions/adr-100.md"]
    assert score_a == min(25.0, 0.25 * 100.0) == 25.0
    assert reasons_a == ["graph:1-hop ADR expansion"]

    # Source score 200.0 (two matching patterns) -> ceiling caps at 25.0.
    wiki_b = _synthetic_wiki(tmp_path, "b")
    _write_article(wiki_b, "decisions/adr-200.md", _adr("decisions/adr-200.md", "ADR 200"))
    _write_article(
        wiki_b,
        "features/source-b.md",
        _feature(
            "Source B",
            applies_to=["src/target.py", "src/*.py"],
            related=["decisions/adr-200.md"],
        ),
    )
    ranked_b = rank_context_articles(
        task=None, paths=["src/target.py"], top_n=4, wiki_root=wiki_b
    )
    by_rel_b = {p.relative_to(wiki_b).as_posix(): (s, r) for s, p, r in ranked_b}
    assert by_rel_b["features/source-b.md"][0] == 200.0
    assert by_rel_b["decisions/adr-200.md"][0] == min(25.0, 0.25 * 200.0) == 25.0

    # Keyword-only source (no path binding, S < 100) -> expansion scores
    # exactly 0.25 * S, strictly below the 25.0 ceiling.
    wiki_c = _synthetic_wiki(tmp_path, "c")
    _write_article(wiki_c, "decisions/adr-500.md", _adr("decisions/adr-500.md", "ADR 500"))
    _write_article(
        wiki_c,
        "features/source-c.md",
        _feature(
            "Source C",
            applies_to=["src/unrelated.py"],
            related=["decisions/adr-500.md"],
            body="Authentication token handling for sessions.",
        ),
    )
    ranked_c = rank_context_articles(
        task="authentication", top_n=4, wiki_root=wiki_c
    )
    by_rel_c = {p.relative_to(wiki_c).as_posix(): s for s, p, _ in ranked_c}
    source_c_score = by_rel_c["features/source-c.md"]
    assert 0.0 < source_c_score < 100.0
    assert by_rel_c["decisions/adr-500.md"] == min(25.0, 0.25 * source_c_score)
    assert by_rel_c["decisions/adr-500.md"] < 25.0


def test_expansion_deduplicates_against_primaries(
    pinned_retrieval: None, tmp_path: Path
) -> None:
    wiki_root = _synthetic_wiki(tmp_path, "dedup")
    _write_article(
        wiki_root,
        "decisions/adr-300.md",
        "---\n"
        "type: decision\n"
        "summary: ADR 300 summary\n"
        "status: accepted\n"
        "last_updated: 2026-12-01\n"
        "applies_to:\n"
        "  - src/target.py\n"
        "---\n\n"
        "# ADR 300\n\nDecision body.\n",
    )
    _write_article(
        wiki_root,
        "features/source.md",
        _feature(
            "Source",
            applies_to=["src/target.py"],
            related=["decisions/adr-300.md"],
        ),
    )
    ranked = rank_context_articles(
        task=None, paths=["src/target.py"], top_n=4, wiki_root=wiki_root
    )
    rels = _rel(ranked, wiki_root)
    assert rels.count("decisions/adr-300.md") == 1
    adr_entries = [
        (s, r) for s, p, r in ranked if p.relative_to(wiki_root).as_posix() == "decisions/adr-300.md"
    ]
    assert adr_entries[0][0] == 100.0
    assert "graph:1-hop ADR expansion" not in adr_entries[0][1]


def test_expansion_never_outranks_signal1_primary(
    pinned_retrieval: None, tmp_path: Path
) -> None:
    wiki_root = _synthetic_wiki(tmp_path, "order")
    _write_article(wiki_root, "decisions/adr-400.md", _adr("decisions/adr-400.md", "ADR 400"))
    _write_article(
        wiki_root,
        "features/source.md",
        _feature(
            "Source",
            applies_to=["src/target.py"],
            related=["decisions/adr-400.md"],
        ),
    )
    ranked = rank_context_articles(
        task=None, paths=["src/target.py"], top_n=4, wiki_root=wiki_root
    )
    rels = _rel(ranked, wiki_root)
    assert rels.index("features/source.md") < rels.index("decisions/adr-400.md")
    scores = {p.relative_to(wiki_root).as_posix(): s for s, p, _ in ranked}
    assert scores["features/source.md"] == 100.0
    assert scores["features/source.md"] > scores["decisions/adr-400.md"]


# --- AC-4: orient exact budget (C-3, C-10..C-14, C-19, C-24) ---


def _surfaced_orients(out: str) -> tuple[list[str], list[str]]:
    """Return (inlined rels, manifest rels) parsed from orient output."""
    inlined: list[str] = []
    for line in out.splitlines():
        if line.startswith("### === Article: "):
            inlined.append(line.removeprefix("### === Article: ").removesuffix(" ==="))
    manifest: list[str] = []
    in_manifest = False
    for line in out.splitlines():
        if "Mandatory Reading Manifest" in line:
            in_manifest = True
            continue
        if in_manifest and line.startswith("- **`" ):
            manifest.append(line.split("`", 2)[1])
    return inlined, manifest


def test_orient_regression_budget_never_exceeds_64000(pinned_retrieval: None) -> None:
    from brain79.core.orient import orient

    for name, task, paths in REGRESSION_CASES:
        out = orient(task=task, paths=paths, wiki_root=REPO_WIKI)
        assert len(out) <= 64000, f"{name}: {len(out)} chars"
        inlined, manifest = _surfaced_orients(out)
        assert len(inlined) + len(manifest) <= 4, (
            f"{name}: surfaced {len(inlined) + len(manifest)}"
        )


def test_orient_budget_manifest_and_surfaced_counts_on_large_fixture(
    pinned_retrieval: None, tmp_path: Path
) -> None:
    from brain79.core.orient import orient

    wiki_root = _synthetic_wiki(tmp_path, "large")
    paths = [f"src/mod{i}.py" for i in range(1, 9)]
    filler = "Detailed governing guidance for this module.\n" * 400
    headings = "\n".join(f"## Heading {j} for this feature section" for j in range(40))
    for i in range(1, 9):
        long_summary = f"Large feature {i} " + "summaryword " * 400
        extra_patterns = [f"src/unused{i}/module{j}.py" for j in range(30)]
        content = _feature(
            f"Large feature {i}",
            applies_to=[f"src/mod{i}.py", *extra_patterns],
            body=f"## Overview\n\n{filler}\n\n{headings}\n",
        )
        # Long summary inflates each manifest entry far beyond any fixed reserve.
        content = content.replace(
            f"summary: Large feature {i} summary", f"summary: {long_summary}"
        )
        _write_article(wiki_root, f"features/feat{i}.md", content)
    ranked = rank_context_articles(
        task="Refactor modules", paths=paths, top_n=8, wiki_root=wiki_root
    )
    ranked_rels = _rel(ranked, wiki_root)
    assert len(ranked_rels) >= 8
    out = orient(task="Refactor modules", paths=paths, max_articles=8, wiki_root=wiki_root)
    assert len(out) <= 64000
    inlined, manifest = _surfaced_orients(out)
    surfaced = inlined + manifest
    assert len(surfaced) <= 8
    assert surfaced == ranked_rels[: len(surfaced)]
    omitted = len(ranked_rels) - len(surfaced)
    overflow = f"+{omitted} more governing articles in INDEX.md"
    if omitted > 0:
        assert overflow in out
    else:
        assert "more governing articles in INDEX.md" not in out


# --- AC-3: context English/monotonic/count-consistent (C-4, C-15, C-16, C-23) ---


def _entry_lines(report: str) -> list[str]:
    return [
        line
        for line in report.splitlines()
        if len(line) > 3 and line[0].isdigit() and ". `" in line
    ]


def test_context_text_english_monotonic_and_count_matches_rank(
    pinned_retrieval: None, tmp_path: Path
) -> None:
    wiki_root = _synthetic_wiki(tmp_path, "ctx")
    _write_article(
        wiki_root,
        "features/auth-handler.md",
        _feature(
            "Authentication handler",
            applies_to=["src/auth.py"],
            body="Authentication token handling for sessions.",
        ),
    )
    _write_article(
        wiki_root,
        "features/auth-notes.md",
        _feature(
            "Authentication notes",
            applies_to=["src/other.py"],
            body="Authentication token notes.",
        ),
    )
    _write_article(
        wiki_root,
        "features/auth-extra.md",
        _feature(
            "Authentication extra",
            applies_to=["src/extra.py"],
            body="Authentication token extra material.",
        ),
    )
    task = "authentication token"
    paths = ["src/auth.py"]
    report = get_context(task, top_n=3, paths=paths, wiki_root=wiki_root)
    ranked = rank_context_articles(
        task=task, paths=paths, top_n=3, wiki_root=wiki_root
    )
    lines = report.splitlines()
    assert lines[0] == "# Context Retrieval Report"
    assert (
        lines[1]
        == "<!-- Ranking: 3-signal engine (path + keyword + graph expansion) -->"
    )
    assert lines[2] == f'Query original: "{task}"'
    assert lines[3] == "Paths: `src/auth.py`"
    assert lines[4] == ""
    assert lines[5] == "## Most relevant articles:"
    entries = _entry_lines(report)
    assert len(entries) == len(ranked)
    assert len(entries) <= 3
    scores = [
        float(line.split("(Score: ")[1].split(")")[0]) for line in entries
    ]
    assert scores == sorted(scores, reverse=True)
    for line in entries:
        assert " - Hits: `" in line
    for marker in SPANISH_MARKERS:
        assert marker not in report

    # Paths given but nothing ranked: ranked branch with the exact empty body.
    empty_report = get_context(
        "zebra quantum flux", top_n=3, paths=["src/missing.py"], wiki_root=wiki_root
    )
    empty_lines = empty_report.splitlines()
    assert "## Most relevant articles:" in empty_lines
    assert "No articles matched the query." in empty_lines
    assert _entry_lines(empty_report) == []


def test_context_fallback_and_empty_wiki_english(
    pinned_retrieval: None, tmp_path: Path
) -> None:
    empty_wiki = _synthetic_wiki(tmp_path, "empty")
    (empty_wiki / "INDEX.md").unlink()
    (empty_wiki / "SCHEMA.md").unlink()
    assert get_context("auth", wiki_root=empty_wiki) == (
        "No valid articles found in the wiki."
    )

    wiki_root = _synthetic_wiki(tmp_path, "fallback")
    _write_article(
        wiki_root,
        "features/recent.md",
        _feature("Recent", applies_to=["src/recent.py"], body="Recent body."),
    )
    report = get_context("the in it", wiki_root=wiki_root)
    lines = report.splitlines()
    assert lines[0] == "# Context Retrieval Report"
    assert lines[1] == "FALLBACK MODE (no valid keywords in query)"
    assert lines[2] == 'Query original: "the in it"'
    assert lines[3] == "Keywords detected: (none)"
    assert lines[4] == ""
    assert lines[5] == "## Recent articles (fallback):"
    entries = _entry_lines(report)
    assert 1 <= len(entries) <= 3
    for marker in SPANISH_MARKERS:
        assert marker not in report


# --- AC-5/AC-6: regression governors (C-17..C-21) ---

_CASES_BY_NAME = {name: (task, paths) for name, task, paths in REGRESSION_CASES}


def test_retrieval_regression_governors_in_first_two_on_path_queries(
    pinned_retrieval: None,
) -> None:
    expected = {
        "S0b": "features/project-upgrade-and-multi-harness-doctor.md",
        "S1": "features/organizational-enforcement.md",
        "S2": "features/transitive-drift-and-ripple-guards.md",
        "S3": "architecture/mcp-server.md",
        "S4": "features/transitive-drift-and-ripple-guards.md",
        "S5": "features/version-governance.md",
        "S6": "features/cross-platform-and-lock-isolation.md",
        "S7": "features/organizational-enforcement.md",
    }
    for name, governor in expected.items():
        task, paths = _CASES_BY_NAME[name]
        ranked = rank_context_articles(
            task=task, paths=paths, top_n=4, wiki_root=REPO_WIKI
        )
        rels = _rel(ranked, REPO_WIKI)
        assert governor in rels[:2], f"{name}: governor {governor} not in first two of {rels!r}"


def test_retrieval_regression_keyword_governors_present(
    pinned_retrieval: None,
) -> None:
    task_d2, _ = _CASES_BY_NAME["D2"]
    ranked_d2 = rank_context_articles(
        task=task_d2, top_n=4, wiki_root=REPO_WIKI
    )
    assert "features/polyglot-ast-guards-and-stats.md" in _rel(ranked_d2, REPO_WIKI)[:2]
    checks = {
        "D2": "decisions/adr-022-polyglot-ast-guards-and-context-stats.md",
        "D4": "decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md",
        "D5": "decisions/adr-019-external-specs-and-requirements-standard.md",
    }
    for name, governor in checks.items():
        task, _paths = _CASES_BY_NAME[name]
        ranked = rank_context_articles(
            task=task, top_n=8, wiki_root=REPO_WIKI
        )
        assert governor in _rel(ranked, REPO_WIKI), (
            f"{name}: governor {governor} missing from {_rel(ranked, REPO_WIKI)!r}"
        )


def test_orient_without_task_stays_lean_on_repository_wiki(
    pinned_retrieval: None,
) -> None:
    from brain79.core.orient import orient

    out = orient(wiki_root=REPO_WIKI)
    assert len(out) <= 8192


# --- AC-7: help text (C-25) ---


def test_retrieval_help_text_states_hard_cap(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from brain79.cli.dispatch import run_cli
    from brain79.server import brain79_context, brain79_orient

    monkeypatch.setenv("COLUMNS", "250")
    expectations = {
        "orient": "Maximum number of governing articles to return (default: 4, including linked decisions)",
        "context": "Maximum number of articles to return (default: 3, including linked decisions)",
        "stats": "Maximum number of governing articles to return in orient() simulation (default: 4, including linked decisions)",
    }
    for cmd, needle in expectations.items():
        code = run_cli(cmd, ["--help"])
        assert code == 0, f"{cmd} --help exit {code}"
        captured = capsys.readouterr()
        assert needle in captured.out, f"{cmd} help missing {needle!r}"
    assert expectations["orient"] in (brain79_orient.__doc__ or "")
    assert expectations["context"] in (brain79_context.__doc__ or "")


# --- AC-8: confinement (C-29, C-30) ---

# E5 re-anchoring (SPEC-202612-content-synchronization C-27, E4 Amendment 2
# precedent): confinement is measured against the E5 stage base and admits
# the E5 content-synchronization paths only; every other assertion below is
# unchanged from the frozen E4 contract.
BASE_SHA = "8a52d494059c603ecac4e3c2392b494909cebcaf"
CANDIDATE_SHA = "9728aef3d2149ff6c56cf8b09350e051fe0a6da5"


def test_candidate_diff_confinement() -> None:
    """C-29/C-30: candidate diff vs base stays inside the allowlist; protected diff is empty."""
    import re as _re

    repo_root = Path(__file__).resolve().parents[1]
    probe = subprocess.run(
        ["git", "-C", str(repo_root), "rev-parse", f"{BASE_SHA}^{{commit}}", f"{CANDIDATE_SHA}^{{commit}}"],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        pytest.skip(f"stage anchors not in this history (squash-merged): {BASE_SHA[:7]}")
    changed_res = subprocess.run(
        ["git", "-C", str(repo_root), "diff", "--no-renames", "--name-only", BASE_SHA, CANDIDATE_SHA],
        capture_output=True, text=True, check=True,
    )
    changed = [p for p in changed_res.stdout.splitlines() if p]
    allowlist = _re.compile(
        r"^src/brain79/core/(context|orient)\.py$"
        r"|^src/brain79/cli/dispatch\.py$"
        r"|^src/brain79/server\.py$"
        r"|^tests/test_bounded_retrieval\.py$"
        r"|^tests/(test_context|test_phase2_adversarial|test_transitive_drift_and_ripple|test_phase19_hierarchical_index)\.py$"
        r"|^tests/test_product_governance_mechanisms\.py$"
        r"|^smoke\.sh$"
        r"|^ARCHITECTURE\.md$"
        r"|^USER_GUIDE\.md$"
        r"|^llms\.txt$"
        r"|^CHANGELOG\.md$"
        r"|^tests/test_content_synchronization\.py$"
        r"|^tests/test_version_governance\.py$"
        r"|^tests/test_phase11_release_docs\.py$"
        r"|^tests/test_handoff_removal\.py$"
        r"|^tests/test_distillation_scar_lint\.py$"
        r"|^specs/2026-12-bounded-retrieval\.md$"
        r"|^specs/evidence/2026-12-bounded-retrieval/.*$"
        r"|^specs/2026-12-content-synchronization\.md$"
        r"|^specs/evidence/2026-12-content-synchronization/.*$"
        r"|^\.brain-79/.*$"
    )
    disallowed = [p for p in changed if not allowlist.search(p)]
    assert disallowed == [], f"paths outside the C-29 allowlist: {disallowed}"
    protected_res = subprocess.run(
        [
            "git", "-C", str(repo_root), "diff", "--no-renames", "--name-only", BASE_SHA, CANDIDATE_SHA, "--",
            "specs/2026-12-opencode-mcp-harness.md",
            "specs/TEMPLATE.md",
            "specs",
            "specs/archive",
            "pyproject.toml",
            ":(exclude)specs/2026-12-bounded-retrieval.md",
            ":(exclude)specs/evidence/2026-12-bounded-retrieval",
            ":(exclude)specs/2026-12-content-synchronization.md",
            ":(exclude)specs/evidence/2026-12-content-synchronization",
        ],
        capture_output=True, text=True, check=True,
    )
    protected = [p for p in protected_res.stdout.splitlines() if p]
    assert protected == [], f"protected surfaces changed: {protected}"

