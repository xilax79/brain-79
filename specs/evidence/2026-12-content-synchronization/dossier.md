---
type: topic
summary: "evidence dossier for SPEC-202612-content-synchronization: measured baselines, alternatives, risks, amendments, and adversarial review ledger"
status: active
last_updated: 2026-12-22
---

# Dossier — SPEC-202612-content-synchronization

## Problem and context

Stage E5 of `docs/wiki-quality-plan-implementation.md` (audit H-05, H-06 content side, H-08 governance side, H-10, F-05/F-06/F-08/F-09). E1–E4 are merged at integration tip `8a52d49`; this stage branch is `feat/wiki-quality-e5-content-sync`. E3 shipped the product mechanisms (doctor parity, `coverage_exclude`, sentence-case migration, decision `applies_to` ban), so every audit number below was re-measured live on 2026-12-22 via `uv run` (the globally installed binary is stale and reports the old 7-point doctor string; the source tree is authoritative).

Preflight measurement (verbatim, 2026-12-22):

- CLI: `uv run python -c "from brain79.cli.dispatch import WHITELIST; print(len(WHITELIST))"` → `24 ['bootstrap', 'ci-check', 'context', 'doctor', 'edit', 'index', 'ingest', 'init', 'lint', 'list', 'merge-drift-lock', 'migrate', 'navigate', 'orient', 'read', 'read-batch', 'schema', 'search', 'session-commit', 'stats', 'update', 'update-project', 'write', 'write-many']`. Public `--help` lists 23 (merge-drift-lock hidden). Root docs and `features/mcp-server.md:21` already state this correctly; stale counts survive in `architecture/roadmap-industrial-scale.md:66` (`27 CLI commands`, a historical phase row) and historical changelog entries (pinned exceptions, not living claims).
- MCP: `MCP_TOOLS` length 9 (`brain79_bootstrap`, `brain79_context`, `brain79_edit`, `brain79_lint`, `brain79_orient`, `brain79_read`, `brain79_read_batch`, `brain79_search`, `brain79_session_commit`).
- Doctor: live `uv run brain79 doctor --format json` returns 9 checks (`binary_and_environment`, `protocol_sync`, `wiki_structure`, `mcp_harnesses`, `locks_and_filesystem`, `git_hooks`, `legacy_schema_migration`, `derived_state_tracking`, `git_merge_driver`); `doctor.py:183` docstring and `dispatch.py:896` help both say 9-point (E3 corrected). Stale residue: `USER_GUIDE.md:266` still says `7-point`.
- Modules: `find src/brain79 -name '*.py' | wc -l` → `51`. `ARCHITECTURE.md` section 4 names 35 module entries and omits 16 by full relative path (pass-1 deepseek catch; basename matching over-credits `__init__.py`/`base.py` collisions, so the full-path/tree comparison governs): `core/auto_map.py`, `core/content_hash_cache.py`, `core/drift_merge.py`, `core/fts_index.py`, `core/git_ops.py`, and all 11 `core/harnesses/*.py` files (`__init__.py`, `_delimited.py`, `agents_md.py`, `antigravity.py`, `base.py`, `claude_code.py`, `copilot.py`, `cursor.py`, `cursor_rules.py`, `lifecycle_hooks.py`, `mcp_json.py`) — the harnesses subpackage is absent from the section-4 tree entirely. `USER_GUIDE.md` section 5 still claims a `28-file module architecture`.
- Root-doc legacy strings: `.drift_manifest.json` at `ARCHITECTURE.md:58,173`; `[← Volver al Índice]` at `ARCHITECTURE.md:206` and `USER_GUIDE.md:217`. Governing article: `architecture/current-state.md` (`applies_to` includes `USER_GUIDE.md`, `ARCHITECTURE.md`, `README.md`); both files are present in `.brain-79/drift.lock`.
- Governance gap: `grep -E "templates/|llms.txt" .brain-79/drift.lock` matches only `src/brain79/templates/__init__.py`; all 6 `src/brain79/templates/*.md` (`AGENTS.md`, `HARNESS_COMPACT.md`, `INDEX.md`, `SCHEMA.md`, `SCHEMA_GENERAL.md`, `SKILL.md`) and `llms.txt` are ungoverned (audit H-08/F-09, still true).
- Changelogs: root `CHANGELOG.md` headers (24): 0.23.0, 0.22.0, 0.21.0, 0.20.0, 0.19.0, 0.18.0, 0.17.0, 0.16.0, 0.15.0, 0.14.0, 0.13.1, 0.13.0, 0.12.0, 0.11.0, 0.10.0, 0.9.2, 0.9.1, 0.9.0, 0.8.1, 0.8.0, 2.0.2, 2.0.0, 1.1.0, 1.0.0; empty `## [Unreleased]` at line 7; no 0.7.2 header (mentioned only in prose). Wiki `changelog/` has 22 articles: one per 0.7.2–0.23.0 plus `legacy-internal-releases.md` (version 2.0.2) consolidating 1.0.0–2.0.2. No release git tags exist (only `squad/*` and `swarm/*` tags), so completeness is pinned against pre-change root headers from git history. Root is ungoverned; wiki is governed and linked from the roadmap.
- Phase-22 prose: `features/hot-path-performance.md` documents FTS5 only. Owners by live `applies_to`: `content_hash_cache.py` → `transitive-drift-and-ripple-guards.md` (applies_to only, zero prose); `drift.py` (WorkspaceIndex) → same manual; `ci_check.py` → `lifecycle-hooks-and-ci-gate.md`; `lint.py` → `organizational-enforcement.md`; `locks.py` (BoundedFifoDict) → `cross-platform-and-lock-isolation.md` (one bullet at line 35, no signature).
- Signature sample (C-17 method, live AST over the ten top modules): `TOTAL 125 HIT 14 PCT 11.2%`. Named-symbol corpus counts in `.brain-79/`: `MAX_ARTICLE_BYTES` 2, `MAX_ORIENT_INLINE_CHARS` 8, `rank_context_articles` 6, `commit_session` 9, `BoundedFifoDict` 1, `content_hash_cache` 1.
- Supersession prose verification (table recorded at pass-1 patch, before any frontmatter is written):

| Pair | Successor prose evidence | Replaced clauses | Branch | Reason |
|---|---|---|---|---|
| 017→013 | ADR-017 Decision: "We recalibrate the active package version from `2.0.2` to `0.7.2`" | ADR-013 version literals (`__version__ = "2.0.0"`) | scoped | Hatchling single-source mechanism in ADR-013 still stands; only the pre-GA calibration replaces its version policy |
| 020→001 | ADR-020 Status: "supersedes the 1:1 22-tool symmetry policy of ADR-001" | ADR-001 1:1 tool symmetry | scoped | Dual-mode hybrid CLI/MCP binary in ADR-001 still stands (server fallback + whitelist dispatch) |
| 023→012 | ADR-023 Context: "stored per-file leaf hashes in a git-ignored `.brain-79/.drift_manifest.json`" | ADR-012 drift-storage coupling | scoped | ADR-012 structural skeletons and backlink rules still stand; only storage location moved to `drift.lock` |
| 024→008 | ADR-024 Context: "proved that a flat `INDEX.md` is the sole on-disk format wall" | ADR-008 flat single-INDEX layout | scoped | ADR-008 pure-routing-table invariant stands and is extended hierarchically |

All four take the C-21 scoped branch: successors gain `supersedes:`, replaced ADRs gain a scoped `## Status` note naming the successor and keep `status: accepted` (no `superseded_by:` key: the decision validator's closed key set rejects it under `unknown_key_policy: strict`, verified live in reset review R1-1; `ARCHITECTURE.md:34` advertising that key is corrected in S1). Deviation from the plan E5 row wording ("marked `superseded`") recorded here per pass-1 minor DS-SP-13: scoped treatment mirrors the E1 ADR-019/026 precedent and avoids retiring standing clauses.
- `feature.version` corpus (12 feature manuals): cli 0.20.0, cross-platform 0.18.0, hot-path 0.22.0, lifecycle-hooks 0.20.0, mcp-server 0.16.0, organizational-enforcement 0.20.0, polyglot-ast 0.20.0, project-upgrade 0.20.0, session-triage 0.8.0, team-collaboration 0.20.0, transitive-drift 0.20.0, version-governance 0.20.0; package version 0.23.0. Scar-date staleness recount: E2 purged all scars, so the audit's 7 scar-dated articles no longer exist as a class; a git-date comparison flags 46 files (mass normalization commits), which is not a material-change signal and is not used.
- Roadmap latency: `3.076829` occurs 0 times in the current roadmap (E2 compaction already removed it; it survives only in the audit doc and a raw session log). Recorded artifact value: `phase22-scale/results.json:790` `"p95_s": 3.059839`.

## Alternatives considered

- Canonical changelog = root `CHANGELOG.md`: rejected because root duplicates governed wiki content, is ungoverned, omits the 0.7.2 header, and deleting 22 governed per-version articles risks silent loss; the wiki set is a version superset and already roadmap-linked. Root becomes a pointer (C-8).
- Full `status: superseded` on all four replaced ADRs: rejected under C-21 because each successor prose replaces enumerated clauses only (E1 ADR-019/026 precedent); full supersession would falsely retire standing clauses (hybrid CLI, structural skeletons, pure routing).
- Signature floor as a manual count or whole-corpus grep: rejected; C-17 pins an AST sample over owning manuals so the measurement is reproducible and cannot be gamed by mentions in non-owning articles.
- Blanket `last_updated` refresh of all 46 git-newer files: rejected; C-23 refreshes only materially changed manuals, matching ADR-028 semantics.

## Risks and rollback

- Changelog pointer reduction breaks `test_root_changelog_entry_parity`, `test_phase11_release_docs`, and `test_handoff_removal` root assertions: S1 updates those governance tests to the wiki-canonical contract in the same commits; historical root content must first be verified present in wiki articles (C-9 coverage test compares against base headers).
- Manual size ceilings: owning manuals gain prose; `near_byte_ceiling` (85% of 20,480 B) may fire — synthesis in place, no append-only scars, split only if lint forces it.
- ADR frontmatter edits re-stamp `drift.lock` digests for ADR targets; confined to frontmatter + Status per Class-1 discipline.
- Rollback: plain revert of the stage merge; no format or schema change is introduced.

## Amendments

- Preflight measurement, recorded at the first freeze-bound draft: preflight applied; pass-1 outcome: saturated (both reviewers 10/10 with ≥4 PATCH tokens; saturation-reset recorded, contract patched, reset pass 1 dispatched).
- Pass-1 patch note (2026-12-22): C-18 baseline 14/125 reproduced under the pinned C-17 method (owners = `applies_to` articles in features/architecture/product/topics; zero-parameter functions count iff name+`(` occurs in an owning manual); the 11/125 reading excludes the 3 zero-parameter hits. Module omissions corrected 14→16 (full-path comparison). Governing articles for C-7 named; changelog test updates pinned in C-26; confinement and smoke pinned in C-27/C-28; AC-1/AC-4 split.
- Approval delegation: project owner delegated approvals to coordinator criteria (plan header, `docs/wiki-quality-plan-implementation.md`); no user escalation. Spec approval, squad gates, and this dossier record that delegation verbatim.

- 2026-12-22: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
- C-27 erratum (2026-12-22): `tests/test_distillation_scar_lint.py` digest re-pin admitted as a forced consequence of the sanctioned C-20 change, because the ADR-023 `supersedes:` frontmatter entry changed the normalized SHA-256 pinned by `test_adr023_evolution_heading_is_evergreen`; the re-pin changes only the expected digest (assertion strength unchanged) and was accepted by both S3 verifiers and both QA reviewers.

## Adversarial review ledger

| Pass | Reviewer | Verdict | Blockers | Majors | Minors | Credits | Budget | Dispositions |
|---|---|---|---|---|---|---|---|---|
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 5 | 12 | 10 | 10 | PATCH(C-1);PATCH(C-17);PATCH(C-18);PATCH(C-19);saturation-reset |
- Baseline: lines=145; c-count=25
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 5 | 4 | 10 | 10 | PATCH(C-7);PATCH(C-17);PATCH(C-18);PATCH(AC-1);PATCH(AC-4);second-saturation-proceed |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 0 | 5 | 4 | 10 | PATCH(C-23);PATCH(C-27) |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 1 | 1 | 5 | 6 | 10 | PATCH(C-3);PATCH(C-6);PATCH(C-17);PATCH(C-20) |
| 2 | pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 5 | 0 | 6 | none |

- Minor SP-6 (deepseek pass 1): C-7 governing article unnamed; pinned in patched C-7 (templates → project-upgrade manual, llms.txt → current-state) under PATCH(C-7) applied by subq row.
- Minor SP-7 (deepseek pass 1): C-10 active-version entry undefined; defined in patched C-10.
- Minor SP-8 (deepseek pass 1): phase-22 signature renderings unpinned; pinned in patched C-12..C-15.
- Minor SP-9 (deepseek pass 1): supersession table absent; recorded above in Problem and context.
- Minor SP-10 (deepseek pass 1): roadmap latency pointer unpinned; patched C-24 requires the figure to equal 3.059839 cited in the same bullet if retained.
- Minor SP-11 (deepseek pass 1): C-6 predicate ambiguous; patched C-6 pins raw-occurrence count 0.
- Minor SP-12 (deepseek pass 1): C-6 dangling exception clause; removed in patched C-6 (no exceptions).
- Minor SP-13 (deepseek pass 1): plan-row `superseded` wording vs C-21 scoped branches; deviation recorded in the supersession table above.
- Minor SP-14 (deepseek pass 1): dossier evidence ledger thin; preflight measurement carries verbatim counts with commands.
- Minor SP-15 (deepseek pass 1): AC bundling; AC-1 and AC-4 split in patched criteria.
- Minor SP-16 (deepseek pass 1): C-23 materially-changed undefined; patched C-23 defines body-diff vs stage base.
- Minor SP-17 (deepseek pass 1): legacy article also carries 2.0.1; harmless superset, noted.
- Minor SP-6 (subq pass 1): contract density 145/160 lines; accepted, advisory only (chars 16082/24000 freeze advisory).
- Minor SP-7 (subq pass 1): C-6 placeholder exception; removed in patched C-6.
- Minor SP-8 (subq pass 1): C-10 active-version entry; defined in patched C-10.
- Minor SP-9 (subq pass 1): C-23 materiality judgment; decidable half pinned in patched C-23 (body-diff rule).

- Blocker DS-reset B-1: frozen E3/E4 confinement + colon-migration tests reject E5 paths; patched C-27 admits their re-anchoring (E4 Amendment 2 precedent) and foreign smoke re-anchoring.
- Blocker SQ-reset R1-1: `superseded_by:` rejected by closed decision key set; patched C-20 drops the key (Status note names successor).
- Major SQ-reset R1-2: baseline dispute (subq 12/125 vs coordinator+deepseek 14/125; any-parameter reading 16/125). Resolution: C-17 now binds the test to the verbatim script below, whose output on the live tree is `125 14` (hits listed in the preflight rerun); the script is the decidable method.
- Minor DS-reset M-1/M-2/M-4, SQ-reset R1-m1..m5: table header renamed and quotes verbatim; touch date pinned to git `%cs` in C-23; `.drift_manifest.json` predicate moved to C-3 (legacy-derived-cache mention allowed, primary-store presentation banned); C-24 vacuity accepted (figure absent today, clause bites only if a figure is retained); 51-module listing recorded below.

Verbatim C-17 measurement script (output: `125 14`):

```python
import ast, pathlib, re
owners = {}
secs = ("features", "architecture", "product", "topics")
for p in pathlib.Path(".brain-79").rglob("*.md"):
    if p.name.startswith("INDEX") or p.parts[1] not in secs: continue
    t = p.read_text(errors="ignore")
    m = re.search(r"^applies_to:\s*\n((?:\s*-\s*.+\n?)+)", t, re.M)
    if m:
        for line in m.group(1).splitlines():
            tgt = line.strip("- ").strip().strip('\"\'')
            owners.setdefault(tgt, []).append(p)
top = ["src/brain79/core/context.py", "src/brain79/core/session_commit.py",
       "src/brain79/core/lint_organizational.py", "src/brain79/core/frontmatter.py",
       "src/brain79/core/drift.py", "src/brain79/core/orient.py",
       "src/brain79/core/wiki.py", "src/brain79/core/validation.py",
       "src/brain79/core/navigation.py", "src/brain79/server.py"]
total = hit = 0
for fp in top:
    s = pathlib.Path(fp).read_text(); tr = ast.parse(s)
    mtext = "\n".join(x.read_text(errors="ignore") for x in owners.get(fp, []))
    for n in tr.body:
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_"):
            total += 1
            params = [a.arg for a in n.args.args] or [a.arg for a in n.args.kwonlyargs]
            for mm in re.finditer(re.escape(n.name) + r"\(", mtext):
                w = mtext[mm.start():mm.start() + 400]
                if not params or params[0] in w:
                    hit += 1; break
print(total, hit)  # 125 14
```

Live module listing (sorted find output, 51 modules): `src/brain79/__init__.py`, `src/brain79/__main__.py`, `src/brain79/cli/__init__.py`, `src/brain79/cli/dispatch.py`, `src/brain79/cli/io.py`, `src/brain79/config.py`, `src/brain79/core/__init__.py`, `src/brain79/core/ast_guards/__init__.py`, `src/brain79/core/ast_guards/base.py`, `src/brain79/core/ast_guards/orchestrator.py`, `src/brain79/core/ast_guards/polyglot.py`, `src/brain79/core/ast_guards/python_inspector.py`, `src/brain79/core/ast_guards/treesitter_inspector.py`, `src/brain79/core/auto_map.py`, `src/brain79/core/bootstrap.py`, `src/brain79/core/ci_check.py`, `src/brain79/core/content_hash_cache.py`, `src/brain79/core/context.py`, `src/brain79/core/curate.py`, `src/brain79/core/doctor.py`, `src/brain79/core/drift_merge.py`, `src/brain79/core/drift.py`, `src/brain79/core/frontmatter.py`, `src/brain79/core/fts_index.py`, `src/brain79/core/git_ops.py`, `src/brain79/core/git_workspace.py`, `src/brain79/core/harnesses/__init__.py`, `src/brain79/core/harnesses/_delimited.py`, `src/brain79/core/harnesses/agents_md.py`, `src/brain79/core/harnesses/antigravity.py`, `src/brain79/core/harnesses/base.py`, `src/brain79/core/harnesses/claude_code.py`, `src/brain79/core/harnesses/copilot.py`, `src/brain79/core/harnesses/cursor.py`, `src/brain79/core/harnesses/cursor_rules.py`, `src/brain79/core/harnesses/lifecycle_hooks.py`, `src/brain79/core/harnesses/mcp_json.py`, `src/brain79/core/init_project.py`, `src/brain79/core/lint_organizational.py`, `src/brain79/core/lint.py`, `src/brain79/core/locks.py`, `src/brain79/core/migration.py`, `src/brain79/core/navigation.py`, `src/brain79/core/orient.py`, `src/brain79/core/session_commit.py`, `src/brain79/core/stats.py`, `src/brain79/core/update.py`, `src/brain79/core/validation.py`, `src/brain79/core/wiki.py`, `src/brain79/server.py`, `src/brain79/templates/__init__.py`.

## Closure checklist

- [ ] Closure motive: recorded at final UAT (E6 batch closure; this spec stays `in_progress` after E5)
- [ ] Evidence pruned at closure: none recorded yet
- [ ] Evidence remainder archived to specs/archive/2026-12-content-synchronization/evidence/
- [ ] Dossier pointer resolves after archive move

[← Back to Index](../INDEX.md)
