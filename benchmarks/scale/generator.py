"""Deterministic synthetic workload generator for SPEC-018 Capability 1."""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from benchmarks.scale.models import (
    ArticleMeta,
    GeneratedWorkload,
    GroundTruthManifest,
    TierSpec,
)
from benchmarks.scale.tiers import (
    DOMAIN_VOCABULARY,
    ZIPFIAN_SHARED_TERMS,
    get_tier_spec,
)
from brain79.core.navigation import is_index_path

_INDEX_DATE_RE = re.compile(r"^last_updated:\s*\d{4}-\d{2}-\d{2}$", re.MULTILINE)
_HANDOFF_WALL_FILENAME_RE = re.compile(
    r"^handoff-\d{4}-\d{2}-\d{2}-\d{6}-\d+(?:-[0-9a-f]{4})?\.md$"
)
_HANDOFF_META_RE = re.compile(
    r"^(created_at|last_updated|git_head|session_id|wiki_digest):\s*.*$",
    re.MULTILINE,
)
_RAW_SESSION_NAME_RE = re.compile(r"^(?:session-|\d{4}-\d{2}-\d{2}).*\.md$")
_RAW_SESSION_META_RE = re.compile(
    r"^(session_id|last_updated|created_at|timestamp|date):\s*.*$",
    re.MULTILINE,
)
_WALL_TIMESTAMP_RE = re.compile(
    r"(?:session-\d{4}-\d{2}-\d{2}-\d{6}-\d+|handoff-\d{4}-\d{2}-\d{2}-\d{6}-\d+(?:-[0-9a-f]{4})?(?:\.md)?|\d{4}-\d{2}-\d{2}-\d{6}-\d+(?:-[0-9a-f]{4})?|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)"
)


class GeneratorDefectError(RuntimeError):
    """Raised when generated workload fails strict lint or ground-truth checks."""


def _isolated_git_env(commit_iso: str | None = None) -> dict[str, str]:
    """Return an isolated subprocess environment that ignores global Git config."""
    env = os.environ.copy()
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    if commit_iso is not None:
        env["GIT_AUTHOR_DATE"] = commit_iso
        env["GIT_COMMITTER_DATE"] = commit_iso
    return env


def _run_git(
    args: list[str],
    cwd: Path,
    *,
    commit_iso: str | None = None,
) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=_isolated_git_env(commit_iso),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise GeneratorDefectError(
            f"git {' '.join(args)} failed in {cwd}: {proc.stderr.strip()}"
        )
    return proc.stdout.strip()


def _run_brain79(
    args: list[str],
    cwd: Path,
    *,
    stdin_text: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = _isolated_git_env()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "brain79", "--project-root", str(cwd), *args],
        cwd=cwd,
        env=env,
        input=stdin_text,
        capture_output=True,
        text=True,
    )


def _commit_timestamp(fixed_date: str, index: int) -> str:
    base = datetime.strptime(fixed_date, "%Y-%m-%d").replace(
        hour=12, minute=0, second=0, tzinfo=timezone.utc
    )
    dt = base + timedelta(seconds=index)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug_for(prefix: str, idx: int) -> str:
    return f"{prefix}-{idx:04d}"


def _section_counts(spec: TierSpec) -> dict[str, int]:
    """Distribute spec.articles across all 6 wiki sections with exact ADR count."""
    total = spec.articles
    adrs = spec.adrs
    remaining = total - adrs
    if remaining < 5:
        raise ValueError(
            f"Tier {spec.name} has too few non-ADR articles ({remaining}) for 5 sections"
        )
    product_count = 1
    changelog_count = max(1, remaining // 10)
    topics_count = max(1, remaining // 10)
    if product_count + changelog_count + topics_count > remaining - 2:
        changelog_count = 1
        topics_count = 1
    governing_total = remaining - product_count - changelog_count - topics_count
    arch_count = max(1, governing_total // 3)
    feat_count = governing_total - arch_count
    return {
        "product": product_count,
        "architecture": arch_count,
        "features": feat_count,
        "decisions": adrs,
        "topics": topics_count,
        "changelog": changelog_count,
    }


def _render_source_file(
    module_name: str,
    file_idx: int,
    topic_terms: tuple[str, ...],
    shared_terms: tuple[str, ...],
) -> str:
    """Render a deterministic Python source module with topic and Zipfian terms."""
    class_name = f"Service{file_idx:05d}"
    terms_literal = ", ".join(f'"{t}"' for t in (*topic_terms, *shared_terms))
    return (
        f'"""Synthetic module {module_name} ({topic_terms[0]})."""\n\n'
        f"from __future__ import annotations\n\n"
        f"MODULE_TERMS: tuple[str, ...] = ({terms_literal})\n\n\n"
        f"class {class_name}:\n"
        f'    """Handles {topic_terms[0]} and {topic_terms[1]} operations."""\n\n'
        f"    def execute_{topic_terms[0]}(self, payload: dict[str, str]) -> dict[str, str]:\n"
        f'        """Process {topic_terms[0]} with {shared_terms[0]} tracking."""\n'
        f'        return {{"module": "{module_name}", "status": "ok", **payload}}\n'
    )


def _render_article_markdown(
    *,
    rel_path: str,
    doc_type: str,
    title: str,
    summary: str,
    fixed_date: str,
    applies_to: tuple[str, ...],
    related: tuple[str, ...],
    topic_terms: tuple[str, ...],
    shared_terms: tuple[str, ...],
    links_in_body: tuple[str, ...],
) -> str:
    """Render a valid, lint-clean Markdown wiki article."""
    lines: list[str] = [
        "---",
        f"type: {doc_type}",
        f"summary: {summary}",
    ]
    if doc_type == "architecture":
        lines.append("stability: stable")
    elif doc_type == "feature":
        lines.extend(["status: shipped", "version: 1.0.0"])
    elif doc_type == "decision":
        lines.extend([
            "status: accepted",
            f"date: {fixed_date}",
            "deciders: [scale-harness]",
        ])
    elif doc_type == "changelog":
        lines.extend(["version: 1.0.0", f"date: {fixed_date}"])
    elif doc_type == "topic":
        lines.append("status: active")

    if applies_to:
        lines.append("applies_to:")
        for pattern in applies_to:
            lines.append(f"  - {pattern}")

    if related:
        lines.append("related:")
        for target in related:
            lines.append(f"  - {target}")

    lines.extend([
        f"last_updated: {fixed_date}",
        "---",
        "",
        f"# {title}",
        "",
    ])

    vocab_line = ", ".join(topic_terms)
    shared_line = ", ".join(shared_terms)

    if doc_type == "decision":
        lines.extend([
            "## Status",
            "",
            f"Accepted on {fixed_date}.",
            "",
            "## Context",
            "",
            f"This record governs {vocab_line} behavior with {shared_line} constraints.",
            "",
            "## Decision",
            "",
            f"Standardize {topic_terms[0]} interfaces across governed modules.",
            "",
            "## Consequences",
            "",
            f"All dependent components align on {topic_terms[1]} contracts.",
        ])
    else:
        lines.extend([
            "## Overview",
            "",
            f"This article documents {vocab_line} responsibilities and {shared_line} invariants.",
            "",
            "## Key behavior",
            "",
            f"- Primary domain focus: {vocab_line}.",
            f"- Cross-cutting concerns: {shared_line}.",
        ])

    if links_in_body:
        lines.extend(["", "## Related references", ""])
        for link_target in links_in_body:
            label = Path(link_target).stem
            lines.append(f"- [{label}](../{link_target})")

    lines.extend(["", "---", "", "[← Back to Index](../INDEX.md)", ""])
    return "\n".join(lines)


def _apply_schema_override(schema_path: Path, max_lines: int) -> None:
    """Record index_max_lines override in .brain-79/SCHEMA.md frontmatter."""
    content = schema_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    lines = content.splitlines()
    out: list[str] = []
    inserted = False
    for line in lines:
        out.append(line)
        if not inserted and line.startswith("schema_version:"):
            out.append(f"index_max_lines: {max_lines}")
            inserted = True
    schema_path.write_bytes(("\n".join(out) + "\n").encode("utf-8"))


def compute_tracked_sha256_manifest(repo_dir: Path) -> dict[str, str]:
    """Return sorted {git_tracked_path: sha256} normalizing wall-clock metadata."""
    raw = subprocess.check_output(
        ["git", "ls-files", "-z"],
        cwd=repo_dir,
        env=_isolated_git_env(),
    )
    paths = sorted(p for p in raw.decode("utf-8").split("\x00") if p)
    manifest: dict[str, str] = {}
    raw_session_idx = 0
    for rel in paths:
        data = (repo_dir / rel).read_bytes()
        norm_key = rel
        if rel.startswith(".brain-79/") and is_index_path(rel):
            text = data.decode("utf-8")
            text = _INDEX_DATE_RE.sub("last_updated: NORMALIZED", text)
            data = text.encode("utf-8")
        elif rel.startswith(".brain-79/handoffs/") and rel.endswith(".md"):
            rel_handoff = Path(rel).relative_to(".brain-79/handoffs")
            fname = rel_handoff.name
            norm_name = (
                "NORMALIZED-current.md"
                if _HANDOFF_WALL_FILENAME_RE.match(fname)
                else fname
            )
            parent_rel = rel_handoff.parent.as_posix()
            norm_key = (
                f".brain-79/handoffs/{norm_name}"
                if parent_rel == "."
                else f".brain-79/handoffs/{parent_rel}/{norm_name}"
            )
            text = data.decode("utf-8")
            text = _HANDOFF_META_RE.sub(r"\1: NORMALIZED", text)
            text = _WALL_TIMESTAMP_RE.sub("NORMALIZED_TS", text)
            data = text.encode("utf-8")
        elif rel.startswith(".brain-79/_raw/sessions/") and rel.endswith(".md"):
            fname = Path(rel).name
            if _RAW_SESSION_NAME_RE.match(fname):
                raw_session_idx += 1
                norm_key = f".brain-79/_raw/sessions/NORMALIZED-{raw_session_idx}.md"
                text = data.decode("utf-8")
                text = _RAW_SESSION_META_RE.sub(r"\1: NORMALIZED", text)
                text = _WALL_TIMESTAMP_RE.sub("NORMALIZED_TS", text)
                data = text.encode("utf-8")

        digest = hashlib.sha256(data).hexdigest()
        manifest[norm_key] = digest
    return dict(sorted(manifest.items()))


def _select_applies_to_patterns(
    pkg_name: str,
    mod_paths: list[str],
    idx: int,
) -> tuple[str, ...]:
    """Select exact-path or glob `applies_to` patterns, capping inline paths at 15."""
    n_files = len(mod_paths)
    if n_files == 1:
        return (mod_paths[0],)
    if n_files > 15:
        return (f"src/{pkg_name}/*.py",) if idx % 2 == 0 else (f"src/{pkg_name}/**/*.py",)
    if idx % 3 == 0:
        return (f"src/{pkg_name}/*.py",)
    if idx % 3 == 1:
        return (f"src/{pkg_name}/**/*.py",)
    return tuple(mod_paths)


def _verify_on_disk_applies_to(
    *,
    repo_dir: Path,
    file_to_article: dict[str, str],
    articles: dict[str, ArticleMeta],
) -> None:
    """Verify on-disk `applies_to` globs match `file_to_article` 1-to-1 (R-1.6)."""
    from brain79.core.frontmatter import parse_frontmatter

    wiki_root = repo_dir / ".brain-79"
    resolved_map: dict[str, str] = {}
    for art_rel, meta in articles.items():
        if not meta.applies_to:
            continue
        art_path = wiki_root / art_rel
        fm, _ = parse_frontmatter(art_path.read_text(encoding="utf-8"))
        raw_patterns = (fm or {}).get("applies_to") or []
        for pat in raw_patterns:
            matched = sorted(
                p.relative_to(repo_dir).as_posix()
                for p in repo_dir.glob(str(pat))
                if p.is_file()
            )
            for src_rel in matched:
                resolved_map[src_rel] = art_rel

    if resolved_map != file_to_article:
        raise GeneratorDefectError(
            f"Ground-truth manifest disagrees with on-disk applies_to "
            f"(resolved={len(resolved_map)} vs expected={len(file_to_article)})"
        )


def generate_workload(
    *,
    tier: str,
    seed: int = 42,
    fixed_date: str = "2026-01-15",
    out_dir: Path | None = None,
    simulated_wall_date: str | None = None,
) -> GeneratedWorkload:
    """Generate a deterministic synthetic Git + brain-79 repository for the given tier."""
    spec = get_tier_spec(tier)
    rng = random.Random(seed)

    owns_workspace = out_dir is None
    workspace_dir = (
        Path(tempfile.mkdtemp(prefix=f"brain79_scale_{spec.name}_"))
        if out_dir is None
        else out_dir
    )
    workspace_dir.mkdir(parents=True, exist_ok=True)
    repo_dir = workspace_dir / "repo"
    manifest_path = workspace_dir / "ground_truth.json"
    if repo_dir.exists():
        raise GeneratorDefectError(f"Target repository already exists: {repo_dir}")
    repo_dir.mkdir(parents=True, exist_ok=True)

    # 1. Initialize isolated Git repo
    _run_git(["init", "-b", "main"], repo_dir)
    _run_git(["config", "user.name", "Scale Benchmark"], repo_dir)
    _run_git(["config", "user.email", "scale@brain79.local"], repo_dir)
    # Derived caches stay untracked in generated repos (repo-local exclude;
    # the committed .brain-79/.gitignore contract is untouched), so generator
    # commits via `git add -A` never stage .brain-79/.cache/.
    _exclude_file = repo_dir / ".git" / "info" / "exclude"
    _exclude_file.parent.mkdir(parents=True, exist_ok=True)
    _exclude_file.write_text(
        (_exclude_file.read_text(encoding="utf-8") if _exclude_file.is_file() else "")
        + ".brain-79/.cache/\n",
        encoding="utf-8",
    )

    # 2. Initialize .brain-79/ via brain79 init_project
    from brain79.core.init_project import init_project
    from brain79.core.navigation import regenerate_index_navigation
    from brain79.core.session_commit import commit_session

    init_project(
        repo_dir,
        install_git_hooks_flag=False,
        profile="software",
        auto_git_init=False,
        harnesses=["agents"],
        install_merge_driver=False,
    )

    # SPEC-202612: init_project seeds foundational articles, but scale fixtures
    # define their own product/architecture articles and exact tier counts.
    # Remove the seeds so generated corpora keep their controlled composition.
    _seed_wiki = repo_dir / ".brain-79"
    for _seed_rel in ("product/overview.md", "architecture/overview.md"):
        (_seed_wiki / _seed_rel).unlink(missing_ok=True)
    for _seed_section in ("product", "architecture"):
        for _seed_index in (_seed_wiki / _seed_section).glob("INDEX*.md"):
            _seed_index.unlink(missing_ok=True)
    from brain79.core.drift import DRIFT_LOCK_FILENAME, load_drift_lock, save_drift_lock

    _seed_lock = load_drift_lock(_seed_wiki)
    if _seed_lock is not None:
        _seed_articles = _seed_lock.get("articles", {})
        for _seed_rel in ("product/overview.md", "architecture/overview.md"):
            _seed_articles.pop(_seed_rel, None)
        if _seed_articles:
            save_drift_lock(_seed_wiki, _seed_lock)
        else:
            (_seed_wiki / DRIFT_LOCK_FILENAME).unlink(missing_ok=True)
    (_seed_wiki / ".navigation_registry.json").unlink(missing_ok=True)
    (_seed_wiki / ".drift_manifest.json").unlink(missing_ok=True)
    regenerate_index_navigation(_seed_wiki, rebuild=True)

    if spec.index_max_lines_override is not None:
        _apply_schema_override(
            repo_dir / ".brain-79" / "SCHEMA.md", spec.index_max_lines_override
        )

    # 3. Compute section counts & allocate governing articles + source files
    counts = _section_counts(spec)
    governing_count = counts["architecture"] + counts["features"]

    # Partition source files across governing articles (disjoint applies_to)
    source_paths: list[str] = []
    file_to_article: dict[str, str] = {}
    article_paths_list: list[str] = []

    for i in range(counts["architecture"]):
        article_paths_list.append(f"architecture/{_slug_for('arch', i)}.md")
    for i in range(counts["features"]):
        article_paths_list.append(f"features/{_slug_for('feat', i)}.md")

    # Assign each governing article a dedicated package directory so globs are disjoint
    files_per_article = spec.source_files // governing_count
    extra_files = spec.source_files % governing_count
    article_applies_to: dict[str, tuple[str, ...]] = {}
    article_vocab: dict[str, tuple[str, ...]] = {}
    article_shared: dict[str, tuple[str, ...]] = {}

    file_counter = 0
    for idx, art_rel in enumerate(article_paths_list):
        n_files = files_per_article + (1 if idx < extra_files else 0)
        pkg_name = f"pkg_{idx:04d}"
        pkg_dir = repo_dir / "src" / pkg_name
        pkg_dir.mkdir(parents=True, exist_ok=True)

        # Deterministic topic + Zipfian shared vocabulary
        t0 = DOMAIN_VOCABULARY[(idx * 3 + rng.randint(0, 7)) % len(DOMAIN_VOCABULARY)]
        t1 = DOMAIN_VOCABULARY[(idx * 5 + 11) % len(DOMAIN_VOCABULARY)]
        topic_terms = (t0, t1, f"domain{idx:04d}")
        # Zipfian bias toward earlier terms in ZIPFIAN_SHARED_TERMS
        s0 = ZIPFIAN_SHARED_TERMS[min(len(ZIPFIAN_SHARED_TERMS) - 1, int(rng.paretovariate(1.5)) - 1)]
        s1 = ZIPFIAN_SHARED_TERMS[(idx + 1) % 4]
        shared_terms = (s0, s1)
        article_vocab[art_rel] = topic_terms
        article_shared[art_rel] = shared_terms

        mod_paths: list[str] = []
        for f_i in range(n_files):
            rel_src = f"src/{pkg_name}/mod_{f_i:04d}.py"
            content = _render_source_file(
                f"{pkg_name}.mod_{f_i:04d}",
                file_counter,
                topic_terms,
                shared_terms,
            )
            (repo_dir / rel_src).write_bytes(content.encode("utf-8"))
            source_paths.append(rel_src)
            file_to_article[rel_src] = art_rel
            mod_paths.append(rel_src)
            file_counter += 1

        # Mix exact paths (when <= 15 files), directory globs, and recursive globs
        article_applies_to[art_rel] = _select_applies_to_patterns(pkg_name, mod_paths, idx)

    # 4. Build all wiki articles including depth >= 3 diamond umbrella DAG & ADRs
    adr_paths = tuple(f"decisions/{_slug_for('adr', i)}.md" for i in range(counts["decisions"]))
    topic_paths = tuple(f"topics/{_slug_for('topic', i)}.md" for i in range(counts["topics"]))
    changelog_paths = tuple(f"changelog/{_slug_for('v0', i)}.md" for i in range(counts["changelog"]))
    product_path = "product/overview.md"

    articles_meta: dict[str, ArticleMeta] = {}
    wiki_writes: list[tuple[str, str]] = []

    # Umbrella DAG:
    # product/overview.md -> architecture/arch-0000.md & architecture/arch-last
    # Diamond: product/overview.md -> arch-0000 -> feat-0000 & feat-0001 -> topic-0000
    # Ensure zero orphan articles by chaining every article into the DAG
    arch_articles = [p for p in article_paths_list if p.startswith("architecture/")]
    feat_articles = [p for p in article_paths_list if p.startswith("features/")]

    # Product overview links to all top-level arch, topics, changelog, and ADRs
    product_links = tuple([*arch_articles, *topic_paths, *changelog_paths, *adr_paths])
    product_md = _render_article_markdown(
        rel_path=product_path,
        doc_type="product",
        title="Product — Synthetic system overview",
        summary="High-level product overview and navigation hub for synthetic workload",
        fixed_date=fixed_date,
        applies_to=(),
        related=product_links[:5],
        topic_terms=("platform", "architecture", "system"),
        shared_terms=ZIPFIAN_SHARED_TERMS[:2],
        links_in_body=product_links,
    )
    wiki_writes.append((product_path, product_md))
    articles_meta[product_path] = ArticleMeta(
        path=product_path,
        doc_type="product",
        applies_to=(),
        topic_vocabulary=("platform", "architecture", "system"),
        boilerplate_rate=0.2,
        umbrella_parents=(),
        linked_adrs=(),
    )

    # Architecture articles (link down to features and ADRs, forming depth >= 3 diamond)
    for i, art_rel in enumerate(arch_articles):
        linked_adr = (adr_paths[i % len(adr_paths)],)
        # Fan out to features so no feature is an orphan
        child_feats = tuple(
            feat_articles[j] for j in range(i, len(feat_articles), len(arch_articles))
        )
        # Diamond merge: both arch-0 and arch-last (or feat-0) link to feat-0 / topic-0
        diamond_target = (feat_articles[0],) if feat_articles else ()
        refs = tuple(dict.fromkeys([*child_feats, *diamond_target, *linked_adr]))
        md = _render_article_markdown(
            rel_path=art_rel,
            doc_type="architecture",
            title=f"Architecture — Component {i:04d}",
            summary=f"Architecture specification for component {i:04d} governing {article_vocab[art_rel][0]}",
            fixed_date=fixed_date,
            applies_to=article_applies_to[art_rel],
            related=refs[:5],
            topic_terms=article_vocab[art_rel],
            shared_terms=article_shared[art_rel],
            links_in_body=refs,
        )
        wiki_writes.append((art_rel, md))
        articles_meta[art_rel] = ArticleMeta(
            path=art_rel,
            doc_type="architecture",
            applies_to=article_applies_to[art_rel],
            topic_vocabulary=article_vocab[art_rel],
            boilerplate_rate=0.25,
            umbrella_parents=(product_path,),
            linked_adrs=linked_adr,
        )

    # Feature articles (link to topic-0000 for diamond merge depth >= 3, plus ADRs)
    for i, art_rel in enumerate(feat_articles):
        linked_adr = (adr_paths[i % len(adr_paths)],)
        parent_arch = arch_articles[i % len(arch_articles)]
        # Depth 3+ diamond: product -> arch-0 -> feat-0 & feat-1 -> topic-0
        diamond_child = (topic_paths[0],) if i < 2 and topic_paths else ()
        refs = tuple(dict.fromkeys([*diamond_child, *linked_adr]))
        md = _render_article_markdown(
            rel_path=art_rel,
            doc_type="feature",
            title=f"Feature — Capability {i:04d}",
            summary=f"Feature documentation for capability {i:04d} covering {article_vocab[art_rel][0]}",
            fixed_date=fixed_date,
            applies_to=article_applies_to[art_rel],
            related=refs,
            topic_terms=article_vocab[art_rel],
            shared_terms=article_shared[art_rel],
            links_in_body=refs,
        )
        wiki_writes.append((art_rel, md))
        articles_meta[art_rel] = ArticleMeta(
            path=art_rel,
            doc_type="feature",
            applies_to=article_applies_to[art_rel],
            topic_vocabulary=article_vocab[art_rel],
            boilerplate_rate=0.3,
            umbrella_parents=(parent_arch,),
            linked_adrs=linked_adr,
        )

    # ADRs
    for i, adr_rel in enumerate(adr_paths):
        t0 = DOMAIN_VOCABULARY[i % len(DOMAIN_VOCABULARY)]
        t1 = DOMAIN_VOCABULARY[(i + 3) % len(DOMAIN_VOCABULARY)]
        md = _render_article_markdown(
            rel_path=adr_rel,
            doc_type="decision",
            title=f"ADR-{i + 1:03d} — {t0.capitalize()} standard",
            summary=f"Architectural decision {i + 1:03d} standardizing {t0} contracts",
            fixed_date=fixed_date,
            applies_to=(),
            related=(product_path,),
            topic_terms=(t0, t1, f"adr{i + 1:03d}"),
            shared_terms=ZIPFIAN_SHARED_TERMS[:2],
            links_in_body=(product_path,),
        )
        wiki_writes.append((adr_rel, md))
        articles_meta[adr_rel] = ArticleMeta(
            path=adr_rel,
            doc_type="decision",
            applies_to=(),
            topic_vocabulary=(t0, t1, f"adr{i + 1:03d}"),
            boilerplate_rate=0.15,
            umbrella_parents=(product_path,),
            linked_adrs=(),
        )

    # Topics
    for i, top_rel in enumerate(topic_paths):
        t0 = DOMAIN_VOCABULARY[(i + 5) % len(DOMAIN_VOCABULARY)]
        md = _render_article_markdown(
            rel_path=top_rel,
            doc_type="topic",
            title=f"Topic — {t0.capitalize()} analysis {i:04d}",
            summary=f"Domain analysis {i:04d} for {t0} workload behavior",
            fixed_date=fixed_date,
            applies_to=(),
            related=(product_path,),
            topic_terms=(t0, "analysis", f"topic{i:04d}"),
            shared_terms=ZIPFIAN_SHARED_TERMS[:2],
            links_in_body=(product_path,),
        )
        wiki_writes.append((top_rel, md))
        articles_meta[top_rel] = ArticleMeta(
            path=top_rel,
            doc_type="topic",
            applies_to=(),
            topic_vocabulary=(t0, "analysis", f"topic{i:04d}"),
            boilerplate_rate=0.2,
            umbrella_parents=(product_path, *feat_articles[:2]) if i == 0 else (product_path,),
            linked_adrs=(),
        )

    # Changelogs
    for i, chg_rel in enumerate(changelog_paths):
        md = _render_article_markdown(
            rel_path=chg_rel,
            doc_type="changelog",
            title=f"Changelog — Release 0.{i}.0",
            summary=f"Release notes for synthetic version 0.{i}.0",
            fixed_date=fixed_date,
            applies_to=(),
            related=(product_path,),
            topic_terms=("release", f"v0.{i}.0"),
            shared_terms=ZIPFIAN_SHARED_TERMS[:2],
            links_in_body=(product_path,),
        )
        wiki_writes.append((chg_rel, md))
        articles_meta[chg_rel] = ArticleMeta(
            path=chg_rel,
            doc_type="changelog",
            applies_to=(),
            topic_vocabulary=("release", f"v0.{i}.0"),
            boilerplate_rate=0.1,
            umbrella_parents=(product_path,),
            linked_adrs=(),
        )

    # Write wiki articles to .brain-79/
    wiki_root = repo_dir / ".brain-79"
    for rel_art, content in wiki_writes:
        dest = wiki_root / rel_art
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content.encode("utf-8"))

    # Regenerate INDEX.md and navigation registry
    prev_max_lines = os.environ.get("BRAIN79_INDEX_MAX_LINES")
    if spec.index_max_lines_override is not None:
        os.environ["BRAIN79_INDEX_MAX_LINES"] = str(spec.index_max_lines_override)
    try:
        regenerate_index_navigation(wiki_root, rebuild=True)
    except Exception as exc:
        raise GeneratorDefectError(f"brain79 navigate failed: {exc}") from exc
    finally:
        if prev_max_lines is None:
            os.environ.pop("BRAIN79_INDEX_MAX_LINES", None)
        else:
            os.environ["BRAIN79_INDEX_MAX_LINES"] = prev_max_lines

    # If simulated_wall_date is provided, stamp all hierarchical index files to verify normalization
    if simulated_wall_date is not None:
        for idx_file in sorted(wiki_root.rglob("*.md")):
            if is_index_path(idx_file.relative_to(wiki_root).as_posix()):
                idx_text = idx_file.read_text(encoding="utf-8")
                idx_text = _INDEX_DATE_RE.sub(f"last_updated: {simulated_wall_date}", idx_text)
                idx_file.write_bytes(idx_text.encode("utf-8"))

    # Populate drift.lock cleanly using brain79 session-commit verified_articles
    commit_idx = 0
    _run_git(["add", "-A"], repo_dir)
    _run_git(
        ["commit", "-m", "chore: initial synthetic source and wiki"],
        repo_dir,
        commit_iso=_commit_timestamp(fixed_date, commit_idx),
    )
    commit_idx += 1

    verify_payload: dict[str, object] = {
        "verified_articles": [
            {
                "path": art_rel,
                "reason": "Initial baseline verification for synthetic scale workload.",
            }
            for art_rel in article_paths_list
        ],
        "session_summary": "Initial baseline drift lock population.",
    }
    if spec.index_max_lines_override is not None:
        os.environ["BRAIN79_INDEX_MAX_LINES"] = str(spec.index_max_lines_override)
    try:
        commit_session(verify_payload, wiki_root=wiki_root)
    except Exception as exc:
        raise GeneratorDefectError(f"brain79 session-commit failed: {exc}") from exc
    finally:
        if prev_max_lines is None:
            os.environ.pop("BRAIN79_INDEX_MAX_LINES", None)
        else:
            os.environ["BRAIN79_INDEX_MAX_LINES"] = prev_max_lines

    _run_git(["add", "-A"], repo_dir)
    _run_git(
        ["commit", "-m", "chore: populate baseline drift.lock"],
        repo_dir,
        commit_iso=_commit_timestamp(fixed_date, commit_idx),
    )
    commit_idx += 1
    drift_lock_commits = 1

    # 5. Build linear commit history up to spec.git_commits
    # Ensure at least spec.min_drift_lock_commits touch .brain-79/drift.lock
    drift_lock_path = wiki_root / "drift.lock"
    remaining_commits = spec.git_commits - commit_idx - 1  # reserve 1 for handoffs
    needed_drift_commits = max(0, spec.min_drift_lock_commits - drift_lock_commits)

    for c_i in range(max(0, remaining_commits)):
        ts = _commit_timestamp(fixed_date, commit_idx)
        if c_i < needed_drift_commits and drift_lock_path.is_file():
            # Deterministically toggle drift.lock indentation (starts at 2 -> 4 -> 2...)
            # so git always records a real diff without altering the strict schema.
            lock_data = json.loads(drift_lock_path.read_text(encoding="utf-8"))
            indent_val = 4 if c_i % 2 == 0 else 2
            drift_lock_path.write_bytes(
                (json.dumps(lock_data, indent=indent_val, sort_keys=True) + "\n").encode(
                    "utf-8"
                )
            )
            _run_git(["add", ".brain-79/drift.lock"], repo_dir)
            _run_git(
                ["commit", "-m", f"chore(wiki): refresh drift.lock #{c_i + 1}"],
                repo_dir,
                commit_iso=ts,
            )
            drift_lock_commits += 1
        else:
            # Touch a deterministic source comment without breaking drift.lock?
            # Note: modifying governed source files would trigger drift alerts!
            # So we update an untracked-by-applies_to README.md or use --allow-empty
            readme = repo_dir / "README.md"
            readme.write_bytes(
                f"# Synthetic Scale Repository ({spec.name})\n\nRevision {commit_idx}.\n".encode("utf-8")
            )
            _run_git(["add", "README.md"], repo_dir)
            _run_git(
                ["commit", "-m", f"chore: synthetic history commit {commit_idx}"],
                repo_dir,
                commit_iso=ts,
            )
        commit_idx += 1

    # 6. Create handoffs: 2 historical/foreign-branch + 1 fresh current-branch handoff
    # Generated workloads model legacy handoff-bearing wikis; v4 init no
    # longer registers the handoffs location (SPEC-202612 fix-s2-c1), so
    # shape the fixture wiki back to the legacy v3 schema.
    from brain79.core.frontmatter import clear_schema_cache, dump_frontmatter, parse_frontmatter

    _schema_meta, _schema_body = parse_frontmatter((wiki_root / "SCHEMA.md").read_text(encoding="utf-8"))
    _schema_meta["schema_version"] = 3
    _schema_meta["handoff_layout"] = "scoped"
    (wiki_root / "SCHEMA.md").write_text(
        dump_frontmatter(_schema_meta, _schema_body), encoding="utf-8", newline="\n"
    )
    clear_schema_cache()
    handoffs_dir = wiki_root / "handoffs"
    handoffs_dir.mkdir(parents=True, exist_ok=True)
    head_sha = _run_git(["rev-parse", "HEAD"], repo_dir)

    hist_1 = (
        "---\n"
        "type: handoff\n"
        "session_type: feature\n"
        "previous_ref: none\n"
        f"created_at: {fixed_date}T08:00:00Z\n"
        "git_branch: feat/legacy-auth\n"
        f"git_head: {head_sha}\n"
        f"last_updated: {fixed_date}\n"
        "---\n\n"
        "# Session handoff — Legacy auth\n\n"
        "## Summary\n\nHistorical foreign-branch handoff for freshness testing.\n\n"
        "## Completed work\n\n- Initialized auth module.\n\n"
        "## Pending work\n\n- None.\n"
    )
    hist_2 = (
        "---\n"
        "type: handoff\n"
        "session_type: bugfix\n"
        "previous_ref: 2026-01-10-080000-feature.md\n"
        f"created_at: {fixed_date}T09:00:00Z\n"
        "git_branch: fix/cache-race\n"
        f"git_head: {head_sha}\n"
        f"last_updated: {fixed_date}\n"
        "---\n\n"
        "# Session handoff — Cache race\n\n"
        "## Summary\n\nSecond historical foreign-branch handoff.\n\n"
        "## Completed work\n\n- Audited cache locks.\n\n"
        "## Pending work\n\n- None.\n"
    )
    (handoffs_dir / f"{fixed_date}-080000-feature.md").write_bytes(hist_1.encode("utf-8"))
    (handoffs_dir / f"{fixed_date}-090000-bugfix.md").write_bytes(hist_2.encode("utf-8"))

    # SPEC-202612 S1/C-2 + S4/C-8: commit_session no longer accepts a
    # handoff input and the handoff write module is deleted. Preserve the
    # generated workload shape with a summary-only commit (raw session
    # log) plus a directly seeded legacy handoff file.
    handoff_payload: dict[str, object] = {
        "session_summary": "Record fresh baseline handoff for scale benchmark.",
    }
    if spec.index_max_lines_override is not None:
        os.environ["BRAIN79_INDEX_MAX_LINES"] = str(spec.index_max_lines_override)
    try:
        commit_session(handoff_payload, wiki_root=wiki_root)
        fresh_handoff = (
            "---\n"
            "type: handoff\n"
            "session_type: maintenance\n"
            f"previous_ref: {fixed_date}-090000-bugfix.md\n"
            f"created_at: {fixed_date}T10:00:00Z\n"
            f"git_head: {head_sha}\n"
            f"last_updated: {fixed_date}\n"
            "---\n\n"
            "# Session handoff — Scale baseline\n\n"
            "## Summary\n\nFresh current-branch handoff for scale benchmark baseline.\n\n"
            "## Completed work\n\n- Generated baseline synthetic workload.\n\n"
            "## Pending work\n\n- Run scale measurements.\n\n"
            "## Boot instruction\n\nRun brain79 orient before measurement.\n"
        )
        _scoped_dir = handoffs_dir / "baseline"
        _scoped_dir.mkdir(parents=True, exist_ok=True)
        (_scoped_dir / f"handoff-{fixed_date}-100000-0000-abcd.md").write_bytes(fresh_handoff.encode("utf-8"))
    except Exception as exc:
        raise GeneratorDefectError(f"brain79 session-commit handoff failed: {exc}") from exc
    finally:
        if prev_max_lines is None:
            os.environ.pop("BRAIN79_INDEX_MAX_LINES", None)
        else:
            os.environ["BRAIN79_INDEX_MAX_LINES"] = prev_max_lines

    _run_git(["add", "-A"], repo_dir)
    _run_git(
        ["commit", "-m", "chore(wiki): record baseline handoffs"],
        repo_dir,
        commit_iso=_commit_timestamp(fixed_date, commit_idx),
    )

    # 7. Run strict lint gate (fail closed on any non-allowlisted error/warning/orphan)
    lint_proc = _run_brain79(["lint", "--strict", "--format", "json"], repo_dir)
    try:
        lint_payload = json.loads(lint_proc.stdout)
    except json.JSONDecodeError as exc:
        raise GeneratorDefectError(
            f"brain79 lint --strict returned invalid JSON: {lint_proc.stdout}\n{lint_proc.stderr}"
        ) from exc

    issues = lint_payload.get("issues", [])
    allowlisted: list[dict[str, object]] = []
    blocking: list[dict[str, object]] = []
    for issue in issues:
        rule = str(issue.get("rule", ""))
        sev = str(issue.get("severity", ""))
        if rule in spec.lint_allowlist:
            allowlisted.append(issue)
        elif sev in {"critical", "error", "warning"} or rule == "orphan_article":
            blocking.append(issue)

    if blocking:
        raise GeneratorDefectError(
            f"Generated {spec.name} workspace failed strict lint ({len(blocking)} blocking issues): "
            f"{json.dumps(blocking[:5], indent=2)}"
        )

    # 7b. Cross-check ground-truth file_to_article against on-disk applies_to globs (R-1.6)
    _verify_on_disk_applies_to(repo_dir=repo_dir, file_to_article=file_to_article, articles=articles_meta)

    # 8. Build and write ground-truth manifest (only after lint and manifest checks pass!)
    ground_truth = GroundTruthManifest(
        tier=spec.name,
        seed=seed,
        fixed_date=fixed_date,
        file_to_article=file_to_article,
        articles=articles_meta,
        adrs=adr_paths,
        max_umbrella_depth=3 if feat_articles and topic_paths else 2,
        diamond_merge_count=1 if len(feat_articles) >= 2 and topic_paths else 0,
        drift_lock_commits=drift_lock_commits,
    )
    ground_truth.write_json(manifest_path)

    sha256_manifest = compute_tracked_sha256_manifest(repo_dir)
    _tracked = _run_git(["ls-files"], repo_dir).splitlines()
    _cache_tracked = [
        p for p in _tracked if "/.cache/" in p or p.startswith(".brain-79/.cache/")
    ] + [p for p in sha256_manifest if "/.cache/" in p]
    if _cache_tracked:
        raise GeneratorDefectError(
            f"Generated {spec.name} workspace tracks derived cache paths: {_cache_tracked[:5]}"
        )
    return GeneratedWorkload(
        tier=spec,
        workspace_dir=workspace_dir,
        repo_dir=repo_dir,
        manifest_path=manifest_path,
        ground_truth=ground_truth,
        sha256_manifest=sha256_manifest,
        allowlisted_lint_issues=allowlisted,
        owns_workspace=owns_workspace,
    )
