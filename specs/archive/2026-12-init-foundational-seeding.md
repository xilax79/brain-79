---
spec_id: SPEC-202612-init-foundational-seeding
title: Init-time foundational seeding of product and architecture umbrella articles
target_version: 0.21.0
status: implemented
owner: xilax79
last_updated: 2026-12-13
related_wiki:
  - architecture/roadmap-industrial-scale.md
  - architecture/current-state.md
  - product/overview.md
  - features/cli.md
  - features/project-upgrade-and-multi-harness-doctor.md
  - features/organizational-enforcement.md
  - features/transitive-drift-and-ripple-guards.md
  - decisions/adr-019-external-specs-and-requirements-standard.md
  - decisions/adr-024-on-disk-format-stability-and-hierarchical-index.md
target_wiki:
  - features/project-upgrade-and-multi-harness-doctor.md
  - features/cli.md
  - product/overview.md
---

# SPEC-202612-init-foundational-seeding — Init-time foundational seeding of product and architecture umbrella articles

## Problem statement and goal

Live UAT on a zero project (fresh `brain79 init`, then one feature article written via `session_commit`) proved that every Phase 21 mechanism fires — `session_commit` advisories, `missing_foundational_article` info lint, `orient` cold-start banners — yet the wiki still ends headless: `product/` and `architecture/` contain only `.gitkeep`, because no `product/overview.md` entry point is ever created and a low-effort agent treats the `info` advisories as FYI. The owner requires the foundational articles to exist from creation time on software projects, with content taken from existing project information when present and a generic minimum skeleton otherwise. This specification delivers that behavior for `brain79 init` only, on the unreleased `v0.21.0` branch (no new phase, no version bump), reusing the Phase 21 standing-wildcard sentinel, primary-anchor selection, and `orient` anchor inlining primitives.

## Non-goals (out of scope)

- **No brownfield auto-creation**: `brain79 migrate`, `brain79 update-project`, `doctor --fix`, and `session_commit` SHALL NOT create missing foundational articles in existing wikis. Brownfield anchoring remains the explicit Phase 21 flow (user/agent creates the article, or `migrate --apply --anchor-product` anchors an existing primary).
- **No `profile: general` seeding**: general wikis receive zero seeded articles.
- **No overwrite semantics**: re-running `init` over an existing wiki SHALL NOT modify, truncate, or delete any existing article, seeded or user-authored.
- **No severity escalation**: `missing_foundational_article` and `unanchored_product_article` keep default `severity="info"`; strict CI on existing wikis stays green. This spec changes creation time only, not the advisory model.
- **No new MCP tools, CLI subcommands, flags, or dependencies**: `MCP_TOOLS` stays 9, `WHITELIST` stays 27, zero-dependency core preserved. No frozen-format break (`schema_version` 3, handoff 2, `drift.lock` `"2.0"`).

## Dependencies

- **Shipped Phase 21 (`SPEC-021`, same branch, unreleased `v0.21.0`)**: standing empty-section wildcard + `EMPTY_SECTION_WILDCARD_DIGEST` sentinel staging at all lock sites (makes day-0 `applies_to: ["<wiki_rel>/features/*.md"]` legal under `enforcement: strict` with zero features), `select_primary_product_anchor`, `orient()` cold-start anchor inlining and banners, `check_missing_foundational_articles`, and the two-phase `migrate_wiki()` restructure (init seeding MUST NOT be implemented inside `migrate_wiki`).
- **Internal seams**: `src/brain79/core/init_project.py` (the only intended creation site), plus the existing write/lock helpers it already uses (`write_article`-equivalent internal path or direct staged writes consistent with `wiki.py` semantics), `frontmatter.py` templates for sentence-case summaries, and any existing project-metadata readers (README title/paragraph); no new seams required.
- **External / optional**: none.

## Constraints and invariants

- **Versioning**: rides unreleased `0.21.0` on `feat/phase-21-product-umbrella-and-anchors`; no bump, no roadmap renumbering in this spec.
- **On-disk format stability**: seeded articles are ordinary articles under the frozen ADR-024 contract; `drift.lock` entries use existing semantics (`count: 0` sentinel when `features/` is empty at init).
- **Concurrency and cross-platform I/O**: creation goes through the existing lock hierarchy and atomic LF writes; POSIX `.as_posix()` normalization; never raises fail-open partial state (an init that cannot stage its seeded articles fails closed with the existing init error surface, leaving no half-seeded wiki claiming success).
- **CLI and MCP symmetry**: no surface change (ADR-020).
- **Documentation style**: seeded summaries use lowercase sentence case (`not val.istitle()`); bodies are minimal and honest — sourced text verbatim or explicit `TODO` placeholders, never invented capabilities, features, or domain claims.
- **One-way `specs/` boundary**: seeded `applies_to` patterns target only `<wiki_rel>/features/*.md` (ADR-019).
- **Determinism and idempotence**: seeding is a pure function of (existing project info, creation date); a second `init` produces byte-identical files.
- **Wiki primacy**: seeded skeletons are starting points for the agent/user to curate via `session_commit`, not substitutes for it; `orient` inlining them at cold start is the intended payoff, not a violation.

## Open questions

All resolved by the owner (`xilax79`, 2026-12-13) before approval:

- [x] **Q-1**: Seed only `product/overview.md`, or also `architecture/overview.md` on software projects? **Decision: both.** The product article is the wiki entry point; the architecture article is its structural counterpart and both are flagged by `missing_foundational_article`.
- [x] **Q-2**: Seed at `init` only, or also create on `migrate`/`update-project` for brownfield wikis? **Decision: `init` only.** Brownfield users request anchoring explicitly.
- [x] **Q-3**: Generic skeleton content, or derived from existing project information? **Decision: use existing information when present** (README title/first paragraph, project name), generic minimum skeleton otherwise; never fabricate.
- [x] **Q-4**: New phase/version, or same branch and release? **Decision: same branch `feat/phase-21-product-umbrella-and-anchors`, unreleased `v0.21.0`, ad-hoc spec (this file); no new phase.**

## Requirements (EARS)

### Capability 1 — Init-time foundational seeding (software profile only)

- **R-1.1**: WHEN `init_project` (via `brain79 init`) creates a NEW wiki (no pre-existing `.brain-79/SCHEMA.md` articles) with `profile == "software"`, THE system SHALL create exactly two seeded articles — `product/overview.md` and `architecture/overview.md` — through the validated write path (strict frontmatter validation, lock staging, index/navigation registration identical to a `session_commit` write of the same content).
- **R-1.2**: THE seeded `product/overview.md` SHALL declare `type: product`, a lowercase sentence-case `summary`, `applies_to: ["<wiki_rel>/features/*.md"]` with dynamic `wiki_rel` (canonical definition 1 of SPEC-021, e.g. `custom_wiki` roots), and `last_updated` equal to the creation date; THE seeded `architecture/overview.md` SHALL declare `type: architecture`, a lowercase sentence-case `summary`, a non-empty `applies_to` headed by the same `"<wiki_rel>/features/*.md"` umbrella pattern, and the same creation `last_updated`.
- **R-1.3**: WHEN project information exists at init time (a `README.md`/`README` title heading or first paragraph, or a project `name` in `pyproject.toml`/`package.json`), THE seeded bodies SHALL incorporate that information verbatim (title heading and a bounded excerpt of the first meaningful paragraph, capped so the article stays a minimum skeleton) and SHALL NOT invent capabilities, features, or domain claims beyond the source text; OTHERWISE THE seeded bodies SHALL be a generic minimum skeleton whose only substantive lines are explicit `TODO` placeholders for purpose, scope, and structure.
- **R-1.4**: IF `profile == "general"` OR the wiki already exists with articles, THEN THE system SHALL create zero seeded articles and SHALL NOT modify any existing file (re-init is a no-op for article content, byte-identical).
- **R-1.5**: IF `features/` contains zero articles at init (the normal day-0 case), THEN THE seeded articles SHALL pass strict validation and `brain79 lint --strict` SHALL exit `0` on the fresh wiki, with the `drift.lock` entries staged as the Phase 21 standing-wildcard sentinel (`count: 0`, `targets: {}`, `EMPTY_SECTION_WILDCARD_DIGEST`) for the empty `features/*.md` pattern.
- **R-1.6**: WHEN `brain79 orient` runs unscoped on a freshly seeded software wiki, THE product anchor SHALL be the seeded `product/overview.md` (same selection and bounded inlining rules as SPEC-021 R-3.3), and no `missing_foundational_article` banner SHALL fire for `product/` or `architecture/`.
- **R-1.7**: THE `brain79 init` result/report SHALL name the seeded articles it created (observable in CLI output), and SHALL name zero seeded articles when R-1.4 applies.

### Capability 2 — Brownfield non-creation invariant

- **R-2.1**: WHILE a wiki already exists (created before this spec or by any other path), `brain79 migrate [--apply]`, `brain79 update-project`, `doctor --fix`, and `commit_session` SHALL NOT create `product/overview.md` or `architecture/overview.md` files that do not already exist; their behavior is byte-identical to SPEC-021, including the Phase 21 advisories and safe/skip/force anchoring of existing primaries.
- **R-2.2**: IF a brownfield software wiki has a corpus and no product anchor, THEN `brain79 lint --strict` SHALL still emit `missing_foundational_article` at `severity="info"` and exit `0` (no new articles, no new severity, no CI breakage).

## Interface and error contract

No new flags, subcommands, MCP tools, or schema keys. `brain79 init` gains one behavior: on a new software-profile wiki it also writes the two seeded articles and lists them in its existing result/report output.

| Interface / input | Failure or edge condition | Expected behavior | Exit code / exception |
|---|---|---|---|
| `brain79 init` (new wiki, `profile: software`) | `features/` empty at creation | Both articles created and valid; sentinel lock entries staged; `lint --strict` exit `0` | Exit `0` |
| `brain79 init` (new wiki, `profile: general`) | — | Zero seeded articles; output names none | Exit `0` |
| `brain79 init` (re-run over existing wiki) | Seeded or user articles already present (possibly edited) | Zero modifications, byte-identical files; output names zero seeded | Exit `0` |
| `brain79 init` (new wiki, unreadable/garbled README) | README exists but has no heading and no usable paragraph | Fall back to generic minimum skeleton; never raise on README content | Exit `0` |
| `brain79 migrate --apply` / `update-project` (brownfield, no anchors) | Corpus exists, `product/` empty | Zero files created; existing Phase 21 anchoring/advisory behavior only | Exit `0` |
| `brain79 init` (new wiki, I/O or lock failure while seeding) | Seeding cannot complete atomically | Fail closed via existing init error surface; no success report claiming seeded articles | Exit `1`/`3` per dispatcher policy |

## Migration and rollout

- **Existing wikis**: unchanged. Seeding happens only inside creation of a new wiki; `migrate`/`update-project` create nothing (R-2.1), so no existing repository gains files or drift from upgrade alone.
- **New wikis**: `init` output gains two articles plus their `drift.lock`/index entries; rollback to `v0.20.0` remains as documented for SPEC-021 (format-valid; old engines may report `missing` drift on sentinel entries until upgraded — accepted A4 asymmetry).
- **Dogfood**: this repository's own wiki already has both articles (user-authored), so re-init/migrate on it is a verified no-op under R-1.4/R-2.1.

## Acceptance criteria (Given / When / Then)

### AC-1 — Fresh software init seeds both anchors and passes strict gates
- **Verifies**: R-1.1, R-1.2, R-1.5, R-1.6, R-1.7
- **Method**: `test`
- **Test ref**: `tests/test_phase21_init_seeding.py::test_ac1_fresh_software_init_seeds_both_anchors`
- **Given**: an empty git repository with `README.md` (`# Frogger Arcade` plus one paragraph) and `src/engine/frogger.js`, `profile: software`, `enforcement: strict`, standard `.brain-79/` root.
- **When**: `brain79 init` runs, followed by `brain79 lint --strict`, `brain79 ci-check --enforcement strict`, and unscoped `brain79 orient`.
- **Then**: `product/overview.md` and `architecture/overview.md` exist with valid frontmatter (`product` umbrella `applies_to: [".brain-79/features/*.md"]`, sentence-case summaries); init output names both; lint and ci-check exit `0`; `drift.lock` carries sentinel entries (`count: 0`, `EMPTY_SECTION_WILDCARD_DIGEST`) while `features/` is empty; `orient` inlines the product anchor under `### Product anchor: product/overview.md` and emits zero `missing_foundational_article` banners.

### AC-2 — Generic minimum skeleton when no project information exists
- **Verifies**: R-1.3 (fallback branch)
- **Method**: `test`
- **Test ref**: `tests/test_phase21_init_seeding.py::test_ac2_generic_minimum_skeleton_without_project_info`
- **Given**: an empty directory with no README, no `pyproject.toml`, no `package.json`, initialized as `profile: software`.
- **When**: `brain79 init` runs and the seeded articles are read.
- **Then**: both articles exist, pass `brain79 lint --strict` exit `0`, their summaries are lowercase sentence-case, and their bodies contain only generic headings plus explicit `TODO` placeholders — no invented product name, features, or domain claims.

### AC-3 — Existing project information is used verbatim, never embellished
- **Verifies**: R-1.3 (sourcing branch), R-1.2
- **Method**: `test`
- **Test ref**: `tests/test_phase21_init_seeding.py::test_ac3_readme_info_used_verbatim`; `tests/test_phase21_init_seeding.py::test_ac3_custom_wiki_and_garbled_readme_fallback`
- **Given**: (a) a repository with `README.md` titled `# Frogger Arcade` and a first paragraph describing a frog-crossing game, and (b) a custom-wiki-root (`custom_wiki/`) software repository with `pyproject.toml` name `frogger-core` and a garbled README with no heading.
- **When**: `brain79 init` runs in each.
- **Then**: on (a) the seeded product body contains the verbatim title `Frogger Arcade` and an excerpt of the source paragraph, and contains no capability claims absent from the README; on (b) seeding still succeeds via the `pyproject.toml` name path or the generic fallback, `applies_to` uses `"custom_wiki/features/*.md"`, and no exception is raised for the garbled README.

### AC-4 — General profile and re-init create/modify nothing
- **Verifies**: R-1.4, R-1.7
- **Method**: `test`
- **Test ref**: `tests/test_phase21_init_seeding.py::test_ac4_general_profile_and_reinit_create_nothing`
- **Given**: (a) a new `profile: general` wiki, (b) a software wiki freshly seeded by AC-1 whose `product/overview.md` the user then edited.
- **When**: `brain79 init` runs on (a), and runs again on (b).
- **Then**: on (a) zero `product/*.md` or `architecture/*.md` articles exist and init output names zero seeded articles; on (b) every file under `.brain-79/` is byte-identical before/after the re-run, including the user-edited seeded article.

### AC-5 — Brownfield surfaces create nothing and keep info severity
- **Verifies**: R-2.1, R-2.2
- **Method**: `test`
- **Test ref**: `tests/test_phase21_init_seeding.py::test_ac5_brownfield_surfaces_create_nothing`
- **Given**: an existing headless software wiki (`features/roman-time.md` only, governing `roman_time.py`, no `product/`, no `architecture/` articles).
- **When**: `brain79 migrate --apply`, `brain79 update-project`, and `brain79 lint --strict --format json` run.
- **Then**: zero new article files exist afterward (`product/` and `architecture/` still contain no articles), lint emits `missing_foundational_article` for both paths at `severity="info"` and exits `0`, and `ci-check --enforcement strict` still passes.

## Wiki impact map

| New or modified code paths | Target `.brain-79/` article | Action (`create` / `update` / `verify`) |
|---|---|---|
| `src/brain79/core/init_project.py` | `features/project-upgrade-and-multi-harness-doctor.md` | `update` |
| `src/brain79/cli/dispatch.py` (init output only, if touched) | `features/cli.md` | `update` |
| Seeded-article behavior as product entry point | `product/overview.md` | `update` |

## Verification gate

All commands must pass with exit code `0` before transitioning status to `implemented`:

```bash
uv run pytest -q
uv run mypy src tests benchmarks scripts/run_scale_benchmark.py
uv run brain79 lint --strict
uv run brain79 ci-check --enforcement strict
uv run brain79 doctor
./smoke.sh
```

## Amendments

| Date | Author | Change summary | Impacted IDs |
|---|---|---|---|
| 2026-12-13 | xilax79 | Owner decisions Q-1..Q-4 recorded at approval: both anchors, init-only, sourced-or-generic content, same branch/release v0.21.0 with no new phase. | Q-1, Q-2, Q-3, Q-4, R-1.1, R-2.1 |
| 2026-12-13 | squad79 stage 1 | Implemented in `init_project()` fresh-create path only (validated batch write, dynamic `wiki_rel` via active `ProjectContext` when present); AC-1..AC-5 tests green, existing empty-wiki test fallout updated with per-test justification in the stage report. | AC-1..AC-5, R-1.1..R-1.7, R-2.1, R-2.2 |

## Wiki distillation checklist (post-implementation)

- [x] Execute every row in `## Wiki impact map` (ADR-018 compliant, `<= 20 KB`, non-overlapping `applies_to`).
- [x] Populate `Test ref` on every `AC-*` entry and ensure all amendments are recorded in `## Amendments`.
- [x] Record any new architectural decision in `.brain-79/decisions/adr-XXX.md` (none required: behavior reuses SPEC-021/ADR-024 primitives).
- [x] Add release notes in `CHANGELOG.md` and `.brain-79/changelog/v0-X-0.md`.
- [x] Update `.brain-79/architecture/roadmap-industrial-scale.md` status and archive link (distillation footer added; phase scope unchanged).
- [x] Set frontmatter `status: implemented` and move this file to `specs/archive/`.
