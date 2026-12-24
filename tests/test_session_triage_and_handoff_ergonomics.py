"""Comprehensive test suite for Phase 6.5: Session knowledge triage,
zero-code research persistence guard, and handoff ergonomics.
"""

from pathlib import Path
from typing import Any
import pytest

from brain79.core.curate import analyze_wiki_state, prepare_curation_guide
from brain79.core.drift import find_matching_workspace_files
from brain79.core.init_project import init_project
from brain79.core.locks import normalize_posix_input, normalize_wiki_rel_path
from brain79.core.session_commit import commit_session
from conftest import downgrade_wiki_to_v3
from brain79.core.wiki import read_article, write_article


def test_normalize_wiki_rel_path_strips_brain79_prefix() -> None:
    """normalize_wiki_rel_path removes redundant leading .brain-79/ or ./.brain-79/ or /.brain-79/."""
    assert normalize_wiki_rel_path(".brain-79/topics/libertadores.md") == "topics/libertadores.md"
    assert normalize_wiki_rel_path("./.brain-79/features/auth.md") == "features/auth.md"
    assert normalize_wiki_rel_path(r".brain-79\decisions\adr-001.md") == "decisions/adr-001.md"
    assert normalize_wiki_rel_path(r".\.brain-79\architecture\overview.md") == "architecture/overview.md"
    assert normalize_wiki_rel_path("/.brain-79/topics/copa.md") == "topics/copa.md"
    assert normalize_wiki_rel_path(".brain-79") == ""
    assert normalize_wiki_rel_path("topics/libertadores.md") == "topics/libertadores.md"
    assert normalize_wiki_rel_path("INDEX.md") == "INDEX.md"


def test_normalize_posix_input_preserves_workspace_brain79_paths(tmp_path: Path) -> None:
    """normalize_posix_input preserves .brain-79/ in applies_to workspace paths for drift detection."""
    assert normalize_posix_input(r".brain-79\SCHEMA.md") == ".brain-79/SCHEMA.md"
    assert normalize_posix_input(".brain-79/SCHEMA.md") == ".brain-79/SCHEMA.md"

    # Verify drift detection matches .brain-79/SCHEMA.md correctly
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    matched = find_matching_workspace_files([".brain-79/SCHEMA.md"], tmp_path)
    assert (tmp_path / ".brain-79" / "SCHEMA.md") in matched


def test_redundant_brain79_prefix_tolerated_in_wiki_read_write(tmp_path: Path) -> None:
    """write_article and read_article seamlessly handle redundant .brain-79/ prefixes."""
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"

    article_content = (
        "---\n"
        "type: topic\n"
        "summary: research notes on copa libertadores 2026\n"
        "---\n"
        "# Copa libertadores 2026\n\n"
        "## Overview\n\n"
        "Research findings and odds analysis.\n\n"
        "[← Volver al Índice](../INDEX.md)\n"
    )

    # Write using .brain-79/ prefix
    rel_path = write_article(".brain-79/topics/copa-libertadores.md", article_content, wiki_root=wiki_root)
    assert "topics/copa-libertadores.md" in rel_path
    assert (wiki_root / "topics" / "copa-libertadores.md").is_file()

    # Read using ./.brain-79/ prefix
    read_back = read_article("./.brain-79/topics/copa-libertadores.md", wiki_root=wiki_root)
    assert "Research findings and odds analysis." in read_back

    # Finding 2 check: check_file_health must not falsely report broken link when given .brain-79/ prefix
    from brain79.core.wiki import check_file_health
    warnings = check_file_health(wiki_root, ".brain-79/topics/copa-libertadores.md", article_content)
    assert not any("Broken local link" in w for w in warnings)


def test_software_profile_supports_topics_and_flexible_h2(tmp_path: Path) -> None:
    """Software profile must support topics/ (type: topic) and accept flexible H2 headers."""
    init_project(tmp_path, profile="software", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"
    downgrade_wiki_to_v3(wiki_root)

    topic_content = (
        "---\n"
        "type: topic\n"
        "summary: Comparative benchmark of serialization formats\n"
        "status: active\n"
        "last_updated: 2026-11-05\n"
        "---\n\n"
        "# Serialization benchmark\n\n"
        "## Benchmark results\n\n"
        "Protobuf is faster than JSON for high-throughput messaging.\n\n"
        "---\n\n"
        "[← Volver al Índice](../INDEX.md)\n"
    )

    write_article("topics/serialization-benchmark.md", topic_content, wiki_root=wiki_root)
    assert (wiki_root / "topics" / "serialization-benchmark.md").exists()

    # SPEC-202612 S4/C-9: a summary-only close succeeds (the retired
    # knowledge-session rejection does not fire) writing only the raw log.
    res = commit_session(
        {"session_summary": "Researched serialization formats in software project."},
        wiki_root=wiki_root,
    )
    assert res["success"] is True
    assert list((wiki_root / "_raw" / "sessions").glob("*.md"))
    assert list((wiki_root / "handoffs").rglob("*.md")) == []


def test_zero_code_research_persistence_and_handoff_ergonomics(tmp_path: Path) -> None:
    """Zero-code research persistence (SPEC-202612 S4/C-9 conversion):

    1. Agent runs in non-git general profile.
    2. Agent persists the research topic article into topics/.
    3. A summary-only session_commit close succeeds writing only the raw
       session log: the retired knowledge-session rejection (formerly in
       validate_handoff_params) must NOT fire, and no handoffs/ artifact
       is created.
    """
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"
    downgrade_wiki_to_v3(wiki_root)

    # Step 1: Agent writes the research article into topics/
    topic_content = (
        "---\n"
        "type: topic\n"
        "summary: multi-tenant saas pricing models and tier structures\n"
        "---\n"
        "# SaaS pricing models\n\n"
        "## Market analysis and tier structures\n\n"
        "- Tier 1: Starter freemium with 10k events.\n"
        "- Tier 2: Pro usage-based with overage caps.\n"
    )
    write_article("topics/saas-pricing-models.md", topic_content, wiki_root=wiki_root)

    # Health check accepts natural structured H2 section in general profile without warnings
    from brain79.core.wiki import check_file_health
    warnings = check_file_health(wiki_root, "topics/saas-pricing-models.md", topic_content)
    assert warnings == []

    # Step 2: summary-only close succeeds (C-9) with no handoff artifact.
    res = commit_session(
        {"session_summary": "Competitive research on multi-tenant SaaS pricing models."},
        wiki_root=wiki_root,
    )
    assert res["success"] is True
    assert list((wiki_root / "_raw" / "sessions").glob("*.md"))
    assert list((wiki_root / "handoffs").rglob("*.md")) == []


def test_session_commit_with_research_article_and_aliases(tmp_path: Path) -> None:
    """commit_session atomically writes topic article and handles alias handoff params."""
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"

    topic_content = (
        "---\n"
        "type: topic\n"
        "summary: investigación de mercado saas 2026\n"
        "---\n"
        "# Mercado saas 2026\n\n"
        "## Análisis de mercado\n\n"
        "Análisis de competidores y modelos de suscripción.\n"
    )

    handoff_dict = {
        "session_type": "research",
        "summary": "Investigación de modelos SaaS completada.",
        "decisions": ["Adoptar modelo de precios freemium con límite de seats."],
        "boot_instruction": "Sesión consultiva finalizada. Listo para la próxima solicitud.",
        "open_questions": ["Ninguna."],
        "next_steps": ["Esperar la siguiente instrucción."],
    }

    # SPEC-202612 S1/C-2: a top-level handoff key rejects before any write.
    with pytest.raises(ValueError, match="handoff"):
        commit_session(
            {
                "writes": [{"path": "topics/mercado-saas.md", "content": topic_content}],
                "handoff": handoff_dict,
                "session_summary": "Investigación de SaaS completada.",
            },
            wiki_root=wiki_root,
        )
    assert not (wiki_root / "topics" / "mercado-saas.md").exists()


def test_session_commit_concatenates_pending_aliases_without_loss(tmp_path: Path) -> None:
    """commit_session forwards all pending aliases (pending_work, next_steps, pending_tasks) without loss."""
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"

    topic_content = (
        "---\n"
        "type: topic\n"
        "summary: task pipeline\n"
        "---\n"
        "# Task pipeline\n\n"
        "## Overview\n\n"
        "Pipeline details.\n"
    )

    handoff_dict = {
        "session_type": "research",
        "summary": "Research with combined task aliases.",
        "pending_work": ["Task from pending_work"],
        "next_steps": ["Task from next_steps"],
        "pending_tasks": ["Task from pending_tasks"],
        "boot_instruction": "Continue with pipeline tasks.",
    }

    # SPEC-202612 S1/C-2: alias-carrying handoff keys reject pre-write.
    with pytest.raises(ValueError, match="handoff"):
        commit_session(
            {
                "writes": [{"path": "topics/pipeline.md", "content": topic_content}],
                "handoff": handoff_dict,
            },
            wiki_root=wiki_root,
        )
    assert not (wiki_root / "topics" / "pipeline.md").exists()

    # Also test placeholder in pending_work does not shadow real task in next_steps
    handoff_placeholder_dict = {
        "session_type": "research",
        "summary": "Placeholder test.",
        "pending_work": ["None."],
        "next_steps": ["Real unshadowed task"],
        "boot_instruction": "Resume real task.",
    }
    with pytest.raises(ValueError, match="handoff"):
        commit_session(
            {
                "writes": [{"path": "topics/pipeline2.md", "content": topic_content}],
                "handoff": handoff_placeholder_dict,
            },
            wiki_root=wiki_root,
        )
    assert not (wiki_root / "topics" / "pipeline2.md").exists()


def test_autofill_defaults_for_common_types(tmp_path: Path) -> None:
    """autofill_deterministic_fields populates sensible defaults (status, version, stability)."""
    from brain79.core.frontmatter import autofill_deterministic_fields

    # Topic default status: active
    meta_topic = autofill_deterministic_fields({"type": "topic", "summary": "test"}, "topics/test.md")
    assert meta_topic["status"] == "active"

    # Feature default status: planned, version: 0.1.0
    meta_feature = autofill_deterministic_fields({"type": "feature", "summary": "test"}, "features/test.md")
    assert meta_feature["status"] == "planned"
    assert meta_feature["version"] == "0.1.0"

    # Architecture default stability: experimental
    meta_arch = autofill_deterministic_fields({"type": "architecture", "summary": "test"}, "architecture/test.md")
    assert meta_arch["stability"] == "experimental"


def test_prepare_curation_guide_profile_aware_general(tmp_path: Path) -> None:
    """prepare_curation_guide outputs general profile directories and the Amnesia Test."""
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"

    # Create dummy .lock file to verify it is excluded from article count
    locks_dir = wiki_root / ".locks"
    locks_dir.mkdir(parents=True, exist_ok=True)
    (locks_dir / "index.lock.md").write_text("locked", encoding="utf-8")

    report = analyze_wiki_state(wiki_root)
    # SCHEMA.md is present (1 file); INDEX.md and .locks/index.lock.md must be excluded!
    assert report.article_count == 1  # INDEX.md and .locks excluded!

    guide = prepare_curation_guide(wiki_root)
    assert "Active Schema Profile: `general`" in guide or "Active Schema Profile" in guide
    assert "`topics/`" in guide
    assert "`decisions/`" in guide
    assert "`context/`" in guide
    assert "The Amnesia Test" in guide
    assert "Type A" in guide
    assert "Type B" in guide
    assert "Type C" in guide


def test_prepare_curation_guide_profile_aware_software(tmp_path: Path) -> None:
    """prepare_curation_guide outputs software profile directories."""
    init_project(tmp_path, profile="software", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"

    guide = prepare_curation_guide(wiki_root)
    assert "Active Schema Profile: `software`" in guide or "Active Schema Profile" in guide
    assert "`features/`" in guide
    assert "`architecture/`" in guide
    assert "`decisions/`" in guide
    assert "`product/`" in guide
    assert "`topics/`" in guide  # Software profile now supports topics!


def test_server_tools_unpack_nested_proxy_args(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """FastMCP server tools unpack nested args dictionary passed by LLM proxy wrappers."""
    from brain79.config import set_project_root
    from brain79.server import brain79_edit, brain79_read, brain79_session_commit

    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    monkeypatch.chdir(tmp_path)
    set_project_root(tmp_path)

    # 1. brain79_session_commit with args wrapper
    commit_write_res = brain79_session_commit(
        args={
            "writes": [
                {
                    "path": "topics/proxy-test.md",
                    "content": "---\ntype: topic\nsummary: proxy test topic\nstatus: active\nlast_updated: 2026-11-05\n---\n# Proxy test\n\n## Overview\nTest.",
                }
            ]
        }
    )
    assert "Transaction Committed Successfully" in commit_write_res

    # 2. brain79_edit with args wrapper
    edit_res = brain79_edit(
        args={
            "path": "topics/proxy-test.md",
            "edits": [{"old_text": "Test.", "new_text": "Updated test."}],
        }
    )
    assert "INDEX.md auto-synced" in edit_res

    # 3. brain79_read with args wrapper
    read_res = brain79_read(args={"path": "topics/proxy-test.md"})
    assert "Updated test." in read_res

    # 3. brain79_session_commit with double-nested proxy wrapper {"tool": "...", "args": {...}}
    nested_call = {
        "tool": "brain79_session_commit",
        "args": {
            "writes": [
                {
                    "path": "topics/nested-commit.md",
                    "content": "---\ntype: topic\nsummary: nested commit test\nstatus: active\nlast_updated: 2026-11-05\n---\n# Nested commit\n\n## Overview\nCommit payload.",
                }
            ],
            "handoff": {
                "session_type": "research",
                "summary": "Nested proxy call test.",
                "completed_work": ["Validated nested args unwrapping"],
                "boot_instruction": "Session completed.",
            },
        },
    }
    # SPEC-202612 S1/C-2: nested args carrying handoff abort naming it.
    commit_res = brain79_session_commit(args=nested_call)
    assert "Transaction Committed Successfully" not in commit_res
    assert "'handoff'" in commit_res
    assert not (tmp_path / ".brain-79" / "topics" / "nested-commit.md").exists()


def test_extended_handoff_aliases_merged_without_loss(tmp_path: Path) -> None:
    """open_loops/action_items/todo merge into pending_work, blockers/risks into gotchas, findings/key_decisions into completed_work."""
    init_project(tmp_path, profile="general", install_git_hooks_flag=False)
    wiki_root = tmp_path / ".brain-79"

    # Write a topic first to satisfy unpersisted research guard
    write_article(
        "topics/market-findings.md",
        "---\ntype: topic\nsummary: market findings\nstatus: active\nlast_updated: 2026-11-05\n---\n# Findings\n\n## Overview\nMarket analysis.",
        wiki_root=wiki_root,
    )

    handoff_dict = {
        "session_type": "research",
        "summary": "Market research session.",
        "findings": ["Finding 1: High customer demand"],
        "key_decisions": ["Decision 1: Focus on enterprise"],
        "open_loops": ["Loop 1: Follow up on survey"],
        "action_items": ["Action 1: Prepare report"],
        "todo": ["Todo 1: Share slides"],
        "risks_and_blockers": ["Risk 1: Survey fatigue"],
        "blockers": ["Blocker 1: Data access pending"],
        "risks": ["Risk 2: Timeline slippage"],
        "boot_instruction": "Review topics/market-findings.md before planning launch.",
    }

    # SPEC-202612 S1/C-2: the handoff commit input was removed; reject pre-write.
    with pytest.raises(ValueError, match="handoff"):
        commit_session(
            {"handoff": handoff_dict},
            wiki_root=wiki_root,
        )
    assert list((wiki_root / "handoffs").rglob("*.md")) == []


def test_normalize_bullet_colons_sentence_case() -> None:
    """normalize_bullet_colons places colons outside bold and lowercases common verbs/adjectives while preserving proper nouns."""
    from brain79.core.frontmatter import normalize_bullet_colons

    raw = (
        "- **Palmeiras:** Llego a la final tras empatar 2-2\n"
        "- **Estudiantes de La Plata:** Logro romper la hegemonia\n"
        "- **Fundamento:** Mayor profundidad de plantel\n"
        "- **Finalistas:** Palmeiras y Boca Juniors\n"
        "- **Campeon proyectado:** Boca Juniors\n"
        "- **Plataforma:** Linux o macOS\n"
        "- **Standard:** ADR-015 compliant\n"
        "1. **Cold Start**: At the start of a session\n"
        "- **Hyphen:** Python-based tooling stays isolated\n"
        "- **Possessive:** Python's installer ships first\n"
        "- **Single:** A slower path wins\n"
        "- **Code:** `code` first here\n"
        "- **Pair:** Boca Juniors wins today\n"
        "- **Triple:** Grand Palace Casino launch\n"
        "```markdown\n"
        "- **Inside Code:** Preserved\n"
        "```\n"
    )

    norm = normalize_bullet_colons(raw)

    assert "- **Palmeiras**: llego a la final tras empatar 2-2\n" in norm
    assert "- **Estudiantes de La Plata**: logro romper la hegemonia\n" in norm
    assert "- **Fundamento**: mayor profundidad de plantel\n" in norm
    assert "- **Finalistas**: palmeiras y Boca Juniors\n" in norm
    assert "- **Campeon proyectado**: boca Juniors\n" in norm
    assert "- **Plataforma**: Linux o macOS\n" in norm
    assert "- **Standard**: ADR-015 compliant\n" in norm
    assert "1. **Cold Start**: at the start of a session\n" in norm
    assert "- **Hyphen**: Python-based tooling stays isolated\n" in norm
    assert "- **Possessive**: Python's installer ships first\n" in norm
    assert "- **Single**: A slower path wins\n" in norm
    assert "- **Code**: `code` first here\n" in norm
    assert "- **Pair**: boca Juniors wins today\n" in norm
    assert "- **Triple**: Grand Palace Casino launch\n" in norm
    assert "- **Inside Code:** Preserved\n" in norm
