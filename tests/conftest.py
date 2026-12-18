import logging
import os
from pathlib import Path
from typing import Generator

import pytest


def strip_seeded_foundational_articles(wiki_root: Path) -> None:
    """Remove SPEC-202612 init-seeded articles, restoring an empty-wiki fixture state.

    Fixtures that exercise pre-seeding mechanics (navigation registry,
    session_commit ripple gates, orient budgets, ...) call this after
    ``init_project`` so their original empty-wiki precondition holds.
    Seeding behavior itself is covered by ``test_phase21_init_seeding.py``.
    """
    seeded_rels = ("product/overview.md", "architecture/overview.md")
    if not any((wiki_root / rel).is_file() for rel in seeded_rels):
        return
    for rel in seeded_rels:
        (wiki_root / rel).unlink(missing_ok=True)
    for section in ("product", "architecture"):
        for index_path in (wiki_root / section).glob("INDEX*.md"):
            index_path.unlink(missing_ok=True)
    from brain79.core.drift import DRIFT_LOCK_FILENAME, load_drift_lock, save_drift_lock

    lock = load_drift_lock(wiki_root)
    if lock is not None:
        articles = lock.get("articles", {})
        for rel in seeded_rels:
            articles.pop(rel, None)
        if articles:
            save_drift_lock(wiki_root, lock)
        else:
            (wiki_root / DRIFT_LOCK_FILENAME).unlink(missing_ok=True)
    for derived in (".navigation_registry.json", ".drift_manifest.json"):
        (wiki_root / derived).unlink(missing_ok=True)
    from brain79.core.navigation import regenerate_index_navigation

    regenerate_index_navigation(wiki_root, rebuild=True)
    from brain79.core.frontmatter import clear_schema_cache

    clear_schema_cache()


def downgrade_wiki_to_v3(wiki_root: Path) -> None:
    """SPEC-202612 S2 fix-s2-c1: fresh wikis are born at v4 (no handoffs
    location registered); legacy handoff-module fixtures downgrade their
    SCHEMA to v3 (+ scoped layout, handoffs/ dir with .gitkeep) so the
    retired-in-S4 module behavior is exercised on a legacy dual-read wiki."""
    from brain79.core.frontmatter import clear_schema_cache, dump_frontmatter, parse_frontmatter

    schema_path = wiki_root / "SCHEMA.md"
    meta, body = parse_frontmatter(schema_path.read_text(encoding="utf-8"))
    meta["schema_version"] = 3
    meta["handoff_layout"] = "scoped"
    schema_path.write_text(dump_frontmatter(meta, body), encoding="utf-8", newline="\n")
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    (handoffs_dir / ".gitkeep").touch(exist_ok=True)
    clear_schema_cache()


@pytest.fixture(autouse=True)
def clean_env() -> Generator[None, None, None]:
    """Purge environment variables related to FastMCP and Brain79 before each test."""
    to_delete = [
        k
        for k in os.environ
        if (
            (k.startswith("BRAIN79_") and k not in ("BRAIN79_PERF_FACTOR", "BRAIN79_FUZZ_SEED"))
            or k.startswith("FASTMCP_")
        )
    ]
    saved = {k: os.environ[k] for k in to_delete}
    for k in to_delete:
        del os.environ[k]

    # Re-apply default FASTMCP banner suppression
    os.environ["FASTMCP_SHOW_SERVER_BANNER"] = "false"

    yield

    current = [
        k
        for k in os.environ
        if (
            (k.startswith("BRAIN79_") and k not in ("BRAIN79_PERF_FACTOR", "BRAIN79_FUZZ_SEED"))
            or k.startswith("FASTMCP_")
        )
    ]
    for k in current:
        if k not in saved:
            del os.environ[k]
    for k, v in saved.items():
        os.environ[k] = v



@pytest.fixture(autouse=True)
def restore_logging() -> Generator[None, None, None]:
    """Restore logger levels for test independence."""
    fastmcp_logger = logging.getLogger("fastmcp")
    mcp_logger = logging.getLogger("mcp")

    orig_fastmcp_level = fastmcp_logger.level
    orig_mcp_level = mcp_logger.level

    yield

    fastmcp_logger.setLevel(orig_fastmcp_level)
    mcp_logger.setLevel(orig_mcp_level)


@pytest.fixture(scope="session")
def xs_workload() -> Generator[object, None, None]:
    """Shared read-only XS synthetic workload for fast offline scale unit tests."""
    from benchmarks.scale.generator import generate_workload

    workload = generate_workload(tier="XS", seed=42, fixed_date="2026-01-15")
    try:
        yield workload
    finally:
        workload.cleanup()
