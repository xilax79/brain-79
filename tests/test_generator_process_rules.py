"""Generator process rules tests (SPEC-202612-generator-process-rules)."""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest

STAGE_BASE_SHA = "7ed9ec2dc5b16257c955fac804337e18401e0c66"


def _require_stage_base(repo_root: Path) -> None:
    res = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "-e", f"{STAGE_BASE_SHA}^{{commit}}"],
        capture_output=True,
    )
    if res.returncode != 0:
        pytest.skip(f"stage base {STAGE_BASE_SHA[:7]} not in this history (squash-merged)")
CONFINEMENT_FILES = [
    "tests/test_product_governance_mechanisms.py",
    "tests/test_bounded_retrieval.py",
    "tests/test_content_synchronization.py",
]
ADMITTED_NAMES = {"c40_added_lines", "c40_extended_lines"}


def _const_str(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _const_str(node.left)
        right = _const_str(node.right)
        if left is not None and right is not None:
            return left + right
    return None


def _extract_forms(text: str) -> tuple[list[str], list[tuple[str, ...]], dict[str, object]]:
    tree = ast.parse(text)
    patterns: list[str] = []
    protected: list[tuple[str, ...]] = []
    admitted: dict[str, object] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "compile" and node.args:
                pattern = _const_str(node.args[0])
                if pattern is not None:
                    patterns.append(pattern)
            if isinstance(node.func, ast.Name) and node.func.id == "_diff_names" and node.args:
                if _const_str(node.args[0]) == "--":
                    protected.append(
                        tuple(s for arg in node.args[1:] if (s := _const_str(arg)) is not None)
                    )
        elif isinstance(node, ast.List):
            strings = [_const_str(elt) for elt in node.elts]
            if "--name-only" in strings and "--" in strings:
                idx = strings.index("--")
                protected.append(tuple(s for s in strings[idx + 1:] if s is not None))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and target.id in ADMITTED_NAMES:
                    value = node.value
                    if value is None:
                        continue
                    try:
                        admitted[target.id] = ast.literal_eval(value)
                    except (ValueError, SyntaxError):
                        admitted[target.id] = ast.dump(value)
    return patterns, protected, admitted


def test_reanchored_allowlists_match_stage_base() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    _require_stage_base(repo_root)
    for rel in CONFINEMENT_FILES:
        current_text = (repo_root / rel).read_text(encoding="utf-8")
        show_res = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"{STAGE_BASE_SHA}:{rel}"],
            capture_output=True, text=True,
        )
        assert show_res.returncode == 0, f"stage base form unresolvable for {rel}: {show_res.stderr}"
        cur_patterns, cur_protected, cur_admitted = _extract_forms(current_text)
        base_patterns, base_protected, base_admitted = _extract_forms(show_res.stdout)
        assert cur_patterns == base_patterns, f"compile patterns differ from stage base in {rel}"
        assert cur_protected == base_protected, f"protected path lists differ from stage base in {rel}"
        assert cur_admitted == base_admitted, f"admitted-line lists differ from stage base in {rel}"


PROCESS_RULE_TOKENS = [
    "synthesize in place or reject",
    "never paste raw tool output",
    "decision articles never declare applies_to",
    "roadmap*.md articles never govern other sections",
    "signature with its parameters",
    "green-close or no close",
    "last_updated in the same commit",
]
TEMPLATE_SURFACES = [
    "src/brain79/templates/SCHEMA.md",
    "src/brain79/templates/SCHEMA_GENERAL.md",
    "src/brain79/templates/AGENTS.md",
    "src/brain79/templates/HARNESS_COMPACT.md",
    "src/brain79/templates/SKILL.md",
]
LONG_SURFACES = [
    "src/brain79/templates/SCHEMA.md",
    "src/brain79/templates/SCHEMA_GENERAL.md",
    "src/brain79/templates/SKILL.md",
    "USER_GUIDE.md",
    ".brain-79/SCHEMA.md",
]
MECHANISM_RULES = [
    "append_only_distillation_scar",
    "distillation_scar_echo",
    "guard_c_signature_missing",
]
GREEN_CLOSE_COMMANDS = [
    "uv run brain79 lint --strict",
    "uv run brain79 ci-check --enforcement strict",
]
WIKI_SYNTHESIS_ARTICLES = [
    "features/project-upgrade-and-multi-harness-doctor.md",
    "features/session-triage-and-research-persistence.md",
    "features/organizational-enforcement.md",
    "product/overview.md",
    "architecture/current-state.md",
    "SCHEMA.md",
]


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (_repo_root() / rel).read_text(encoding="utf-8")


def _distillation_segment(text: str) -> str:
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if re.match(r"^#{2,4} Distillation rules$", line)), None)
    assert start is not None, "no distillation rules heading"
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ") or lines[i].startswith("### ")), len(lines))
    return "\n".join(lines[start + 1:end]).strip()


def test_process_rule_tokens_present_in_every_surface() -> None:
    _require_stage_base(_repo_root())
    from brain79 import __version__
    from brain79.core.harnesses._delimited import extract_delimited_block, render_compact_harness_block

    for rel in TEMPLATE_SURFACES:
        text = _read(rel)
        for token in PROCESS_RULE_TOKENS:
            assert token in text, f"{token!r} missing from template {rel}"
        assert re.search(r"^#{2,4} Distillation rules$", text, re.MULTILINE), f"no distillation subsection in {rel}"
    index_show = subprocess.run(
        ["git", "-C", str(_repo_root()), "show", f"{STAGE_BASE_SHA}:src/brain79/templates/INDEX.md"],
        capture_output=True, text=True,
    )
    assert index_show.returncode == 0
    assert _read("src/brain79/templates/INDEX.md") == index_show.stdout, "INDEX.md template must stay unchanged"
    agents_rendered = _read("src/brain79/templates/AGENTS.md").replace("{{VERSION}}", __version__)
    agents_block = extract_delimited_block(agents_rendered)
    compact_block = render_compact_harness_block()
    generated = {
        "AGENTS.md": agents_block,
        "CLAUDE.md": compact_block,
        ".cursor/rules/brain79.mdc": compact_block,
        ".github/copilot-instructions.md": compact_block,
    }
    for rel, expected_block in generated.items():
        block = extract_delimited_block(_read(rel))
        assert block == expected_block, f"managed block in {rel} differs from rendered template"
        for token in PROCESS_RULE_TOKENS:
            assert token in block, f"{token!r} missing from generated block {rel}"
    skill_expected = _read("src/brain79/templates/SKILL.md").replace("{{VERSION}}", __version__)
    assert _read(".agents/plugins/brain79/skills/brain79-wiki/SKILL.md") == skill_expected


def test_schema_mirror_user_guide_and_mechanism_pointers() -> None:
    _require_stage_base(_repo_root())
    from brain79.core.frontmatter import parse_frontmatter

    schema_text = _read(".brain-79/SCHEMA.md")
    for token in PROCESS_RULE_TOKENS:
        assert token in schema_text, f"{token!r} missing from .brain-79/SCHEMA.md"
    assert _distillation_segment(schema_text) == _distillation_segment(_read("src/brain79/templates/SCHEMA.md")), "SCHEMA mirror subsection differs from template"
    base_show = subprocess.run(
        ["git", "-C", str(_repo_root()), "show", f"{STAGE_BASE_SHA}:.brain-79/SCHEMA.md"],
        capture_output=True, text=True,
    )
    assert base_show.returncode == 0, base_show.stderr
    cur_meta, _ = parse_frontmatter(schema_text)
    base_meta, _ = parse_frontmatter(base_show.stdout)
    assert set(cur_meta) == set(base_meta), "SCHEMA frontmatter keys changed"
    assert str(cur_meta.get("last_updated")) == str(base_meta.get("last_updated")), "SCHEMA last_updated changed"
    user_guide = _read("USER_GUIDE.md")
    scenario_start = user_guide.index("### Scenario 4")
    scenario_end = user_guide.index("## 3. Interface reference")
    scenario = user_guide[scenario_start:scenario_end]
    assert re.search(r"^#{2,4} Distillation rules$", scenario, re.MULTILINE), "no distillation subsection under wrap-up scenario"
    for token in PROCESS_RULE_TOKENS:
        assert token in scenario, f"{token!r} missing from USER_GUIDE wrap-up subsection"
    for rel in LONG_SURFACES:
        text = schema_text if rel == ".brain-79/SCHEMA.md" else _read(rel)
        for rule in MECHANISM_RULES:
            assert rule in text, f"{rule} missing from long surface {rel}"
        for command in GREEN_CLOSE_COMMANDS:
            assert command in text, f"{command!r} missing from long surface {rel}"


def test_wiki_synthesis_scar_free_and_templates_governed() -> None:
    from brain79 import __version__
    from brain79.core.drift import compute_file_content_digest, load_drift_lock
    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.lint_organizational import check_append_only_distillation_scar

    wiki_root = _repo_root() / ".brain-79"
    for rel in WIKI_SYNTHESIS_ARTICLES:
        assert (wiki_root / rel).is_file(), f"missing wiki article {rel}"
    scar_files = [wiki_root / rel for rel in WIKI_SYNTHESIS_ARTICLES if rel != "SCHEMA.md"]
    issues = check_append_only_distillation_scar(wiki_root, md_files=scar_files)
    assert issues == [], f"distillation scars in synthesized articles: {issues}"
    for rel in WIKI_SYNTHESIS_ARTICLES[:3]:
        meta, _ = parse_frontmatter((wiki_root / rel).read_text(encoding="utf-8"))
        assert str(meta.get("version")) == str(__version__), f"{rel} version changed"
    lock = load_drift_lock(wiki_root)
    assert lock is not None
    entry = lock["articles"]["features/project-upgrade-and-multi-harness-doctor.md"]
    for rel in TEMPLATE_SURFACES:
        assert rel in entry["targets"], f"{rel} not governed by project-upgrade manual in drift.lock"
        assert entry["targets"][rel] == compute_file_content_digest(_repo_root() / rel), f"drift digest stale for {rel}"


def test_reaudit_doc_structure_and_evidence() -> None:
    import ast as _ast

    from brain79.core.frontmatter import parse_frontmatter
    from brain79.core.validation import _mask_code_fences

    repo_root = _repo_root()
    doc_path = repo_root / "docs/wiki-quality-reaudit-2026-12.md"
    assert doc_path.is_file(), "re-audit doc missing"
    text = doc_path.read_text(encoding="utf-8")
    headings = re.findall(r"^## (H-\d\d: .*)$", text, re.MULTILINE)
    assert [h[:4] for h in headings] == [f"H-{i:02d}" for i in range(1, 12)]
    for heading in headings:
        for word in re.findall(r"[A-Za-z]+", heading)[1:]:
            assert not (word[:1].isupper() and not word.isupper()), f"title-case word {word!r} in heading {heading!r}"
    sections = re.split(r"^## H-\d\d: .*$", text, flags=re.MULTILINE)[1:]
    assert len(sections) == 11
    for idx, section in enumerate(sections, start=1):
        assert re.search(r"^Verdict: (closed|open)$", section, re.MULTILINE), f"no verdict line in H-{idx:02d}"
    wiki_root = repo_root / ".brain-79"
    annex = re.compile(r"^(SPEC-[0-9A-Za-z]+|Phase \d+ (closure|fix-|S\d|Stage|distillation))|digests? restamped", re.IGNORECASE)
    scar_lines = scar_articles = 0
    for section_dir in ("product", "architecture", "features", "decisions", "topics"):
        for md_file in sorted((wiki_root / section_dir).rglob("*.md")):
            if md_file.name.startswith("INDEX"):
                continue
            body = _mask_code_fences(md_file.read_text(encoding="utf-8"))
            hits = sum(1 for line in body.splitlines() if annex.search(line) and not line.strip().startswith("#"))
            scar_lines += hits
            scar_articles += 1 if hits else 0
    claim = re.search(r"scar recount: `(\d+)` lines in `(\d+)` articles", text)
    assert claim, "scar recount claim missing from re-audit doc"
    assert (int(claim.group(1)), int(claim.group(2))) == (scar_lines, scar_articles)
    from brain79.cli.dispatch import WHITELIST
    from brain79.server import MCP_TOOLS

    public = len([name for name in WHITELIST if name != "merge-drift-lock"])
    assert f"{public} public subcommands" in text
    assert "merge-drift-lock" in text
    assert f"{len(WHITELIST)} `WHITELIST` entries" in text
    assert f"{len(MCP_TOOLS)} MCP tools" in text
    for succ, pred in (("017", "013"), ("020", "001"), ("023", "012"), ("024", "008")):
        assert f"{succ}→{pred}" in text, f"supersession pair {succ}->{pred} missing from doc"
        succ_file = next((wiki_root / "decisions").glob(f"adr-{succ}-*.md"))
        pred_file = next((wiki_root / "decisions").glob(f"adr-{pred}-*.md"))
        succ_meta, _ = parse_frontmatter(succ_file.read_text(encoding="utf-8"))
        assert f"decisions/{pred_file.name}" in [str(v) for v in (succ_meta.get("supersedes") or [])]
    owners: dict[str, list[Path]] = {}
    for md_file in sorted(wiki_root.rglob("*.md")):
        parts = md_file.relative_to(wiki_root).parts
        if md_file.name.startswith("INDEX") or parts[0] not in ("features", "architecture", "product", "topics"):
            continue
        try:
            meta, _ = parse_frontmatter(md_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        for target in [str(v) for v in (meta.get("applies_to") or [])]:
            owners.setdefault(target, []).append(md_file)
    top_modules = [
        "src/brain79/core/context.py", "src/brain79/core/session_commit.py",
        "src/brain79/core/lint_organizational.py", "src/brain79/core/frontmatter.py",
        "src/brain79/core/drift.py", "src/brain79/core/orient.py",
        "src/brain79/core/wiki.py", "src/brain79/core/validation.py",
        "src/brain79/core/navigation.py", "src/brain79/server.py",
    ]
    total = hit = 0
    for fp in top_modules:
        tree = _ast.parse((repo_root / fp).read_text(encoding="utf-8"))
        mtext = "\n".join(x.read_text(encoding="utf-8") for x in owners.get(fp, []))
        for node in tree.body:
            if isinstance(node, _ast.FunctionDef) and not node.name.startswith("_"):
                total += 1
                params = [a.arg for a in node.args.args] or [a.arg for a in node.args.kwonlyargs]
                for match in re.finditer(re.escape(node.name) + r"\(", mtext):
                    if not params or params[0] in mtext[match.start():match.start() + 400]:
                        hit += 1
                        break
    assert total == 126, total
    sig_claim = re.search(r"(\d+) of 126", text)
    assert sig_claim and int(sig_claim.group(1)) == hit, f"signature claim does not match live recount {hit} of {total}"
    for case in ("D1", "D2", "D3", "D4", "D5", "S0b", "S1", "S2", "S3", "S4", "S5", "S6", "S7"):
        assert re.search(rf"\b{case}\b", text), f"retrieval case {case} missing from doc"
    assert "64000" in text and "52446" in text
