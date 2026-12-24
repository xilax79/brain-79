---
spec_schema: 2
spec_id: SPEC-202612-generator-process-rules
title: Codify generator process rules, re-anchor stage confinement tests, and re-audit H-01 to H-11
kind: refactor
status: in_progress
owner: xilax79
last_updated: 2026-12-22
dossier: specs/evidence/2026-12-generator-process-rules/dossier.md
depends_on: [SPEC-202612-content-synchronization, SPEC-202612-bounded-retrieval, SPEC-202612-product-governance-mechanisms, SPEC-202612-scar-eradication-roadmap-compaction, SPEC-202612-spec-contract-reconciliation]
superseded_by:
context_refs:
  - docs/wiki-quality-plan-implementation.md
  - docs/wiki-quality-audit-2026-12.md
  - docs/multi-orchestration-performance-review-2026-12.md
  - .brain-79/decisions/adr-028-feature-version-semantics.md
  - .brain-79/features/session-triage-and-research-persistence.md
  - .brain-79/features/project-upgrade-and-multi-harness-doctor.md
  - src/brain79/templates/SCHEMA.md
  - src/brain79/core/harnesses/_delimited.py
verification_commands:
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run pytest -q tests/test_generator_process_rules.py
  - uv run pytest -q tests/test_product_governance_mechanisms.py tests/test_bounded_retrieval.py tests/test_content_synchronization.py
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-generator-process-rules.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-content-synchronization.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-bounded-retrieval.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-product-governance-mechanisms.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs
  - bash scripts/check_test_totals.sh
  - bash smoke.sh
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high
  rounds: 3
frozen_sha256: 6f66d8777d31729f16d436a30f3fde34a61f8c5bf2f753770439eabc09b73ed9
---

# Codify generator process rules, re-anchor stage confinement tests, and re-audit H-01 to H-11

## Invariants and non-goals

- No runtime code under `src/brain79/**/*.py` changes except the five edited `src/brain79/templates/*.md` surfaces named below (the sixth template, `INDEX.md`, stays routing-only and unchanged); no `schema_version`, package-version, `main`, or push change; rollback is a revert of the stage merge.
- No spec closure in this stage: the five `in_progress` specs (E1-E5) and this spec stay `in_progress` at the candidate for the final user UAT batch closure.
- Wiki edits go through `session_commit` only; direct `.brain-79/` file edits are forbidden; `src/brain79/templates/INDEX.md` stays routing-only and unchanged.
- Template, generated-copy, and `USER_GUIDE.md` prose added by this spec SHALL keep the existing zero-occurrence sweep for the retired transition feature token in `smoke.sh` and `tests/test_handoff_removal.py`.

## Behavioral contract

- **C-1**: THE three `test_candidate_diff_confinement` tests (E3 in `tests/test_product_governance_mechanisms.py`, E4 in `tests/test_bounded_retrieval.py`, E5 in `tests/test_content_synchronization.py`) SHALL diff the fixed pair base `8a52d494059c603ecac4e3c2392b494909cebcaf` to candidate `9728aef3d2149ff6c56cf8b09350e051fe0a6da5`, with no `HEAD` or working-tree endpoint.
- **C-2**: THE `test_colon_migration_is_synthesis_preserving` test SHALL keep base `8c700afcce240ba613eb79d02b99f7c5b15b1255` and SHALL read each candidate article from `git show 9728aef3d2149ff6c56cf8b09350e051fe0a6da5:.brain-79/<rel>`, never from the working tree.
- **C-3**: THE allowlist pattern text, protected path lists, and admitted-line lists of the four C-1/C-2 tests SHALL stay textually equal to their stage-base (`7ed9ec2dc5b16257c955fac804337e18401e0c66`) forms, compared by a snapshot test reading those forms via `git show` at the stage base; only anchor constants, diff endpoints, candidate-text source, and the C-4 helper/dossier sources may differ, and no path outside a tip allowlist SHALL be admitted (the E5 erratum lesson).
- **C-4**: THE E3 confinement helper SHALL gain an optional candidate parameter (worktree mode retained when omitted, so the scratch rename test at `test_candidate_diff_confinement_detects_rename_from_protected` stays unchanged), and THE E5 dossier erratum assertion SHALL read the dossier blob from the candidate tree, not the live file.
- **C-5**: THE three moving smoke checks (`NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, `NEW S3@e2--scars--roadmap AC-11`) SHALL re-anchor the AC-11 changed-file and protected diffs to the fixed pair base `8a52d494059c603ecac4e3c2392b494909cebcaf` to candidate `9728aef3d2149ff6c56cf8b09350e051fe0a6da5`, SHALL keep the two AC-10 checks protected-only over that same fixed pair, while the AC-11 mechanism grep (which requires `src/brain79/core/lint_organizational.py` changed) SHALL keep base `8c700afcce240ba613eb79d02b99f7c5b15b1255` with the same candidate; description strings, allowlist, and protected predicates SHALL stay unchanged, and every other smoke check SHALL stay unchanged except C-20 additions.
- **C-6**: THE S1 slice SHALL touch only `tests/test_product_governance_mechanisms.py`, `tests/test_bounded_retrieval.py`, `tests/test_content_synchronization.py`, `tests/test_generator_process_rules.py` (only the C-3 snapshot test in S1), and the C-5 lines of `smoke.sh`, and SHALL turn the 4 tip-red tests green with no other test-count loss (same test names, no new skip).
- **C-7**: THE six distillation rules SHALL be stated with these exact plain-text grep tokens (rule 3 carries two tokens, neither containing backticks): `synthesize in place or reject`, `never paste raw tool output`, `decision articles never declare applies_to`, `roadmap*.md articles never govern other sections`, `signature with its parameters`, `green-close or no close`, and `last_updated in the same commit`, matched in surfaces as literal substrings.
- **C-8**: THE templates `src/brain79/templates/SCHEMA.md`, `SCHEMA_GENERAL.md`, `AGENTS.md`, `HARNESS_COMPACT.md`, and `SKILL.md` SHALL each contain every C-7 token at least once, in a sentence-case distillation subsection or list item naming the actor and the required action.
- **C-9**: THE generated copies `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, and `.github/copilot-instructions.md` SHALL be regenerated through `brain79 update-project` and the init harness sync paths (`sync_agents_manifest` for `AGENTS.md`, compact harness adapters for the other three) so each delimited managed block equals its rendered template block and contains every C-7 token, and `.agents/plugins/brain79/skills/brain79-wiki/SKILL.md` SHALL equal the rendered `SKILL.md` template as a whole file (it carries no delimiters).
- **C-10**: THE repo normative `.brain-79/SCHEMA.md` SHALL contain every C-7 token in a distillation subsection mirroring the template SCHEMA text, with its frontmatter keys and `last_updated` value preserved.
- **C-11**: THE `USER_GUIDE.md` wrap-up/distillation area SHALL gain a sentence-case subsection containing every C-7 token, placed under the existing session wrap-up scenario heading.
- **C-12**: THE long surfaces (`SCHEMA.md` template, `SCHEMA_GENERAL.md`, `SKILL.md`, `USER_GUIDE.md`, `.brain-79/SCHEMA.md`) SHALL name the mechanical enforcers `append_only_distillation_scar`, `distillation_scar_echo`, and `guard_c_signature_missing` beside the rules they enforce, instead of restating mechanism prose.
- **C-13**: THE `green-close or no close` rule SHALL pin its decidable half in every long surface: `uv run brain79 lint --strict` and `uv run brain79 ci-check --enforcement strict` exit 0 in the same commit as the documentation change, with no documentation-only bypass.
- **C-14**: THE wiki synthesis SHALL land through `session_commit` editing exactly `features/project-upgrade-and-multi-harness-doctor.md`, `features/session-triage-and-research-persistence.md`, `features/organizational-enforcement.md`, `product/overview.md`, `architecture/current-state.md`, and `SCHEMA.md`, each synthesizing into an existing section with net scar count 0; the three edited feature manuals already carry `version: 0.23.0` (the current package version), so their ADR-028 version refresh is a no-op and no other `version:` value changes.
- **C-15**: THE `.brain-79/drift.lock` entries for the edited templates SHALL be restamped in the same commit, and editing any edited template SHALL still drift `features/project-upgrade-and-multi-harness-doctor.md`.
- **C-16**: THE re-audit SHALL be `docs/wiki-quality-reaudit-2026-12.md` with sentence-case headings, one section per finding `H-01` to `H-11`, and a `Verdict: closed` or `Verdict: open` line in each section.
- **C-17**: THE re-audit SHALL record fresh measured evidence per finding, including at minimum: distillation-scar regex recount `0`, the single living CLI count (23 public subcommands, hidden `merge-drift-lock`, 24 `WHITELIST` entries, 9 MCP tools), the four supersession pairs (017→013, 020→001, 023→012, 024→008), the signature sample result as `N of 125` by the E5 pinned method, and retrieval spot checks over the 13 tasks pinned as `REGRESSION_CASES` entries D1-D5 and S0b, S1-S7 in `tests/test_bounded_retrieval.py` (entry X excluded) showing the 64000-char and article-cap bounds.
- **C-18**: THE signature number in the re-audit SHALL equal a live recount by the E5 pinned signature method (ten top modules, owning-manual window rule) run on the candidate tree.
- **C-19**: THE frozen battery SHALL pass on the candidate: `lint --strict` exit 0, `ci-check --enforcement strict` exit 0, every spec validator named in `verification_commands` exit 0, governance/golden/scar/bounded/product tests pass, and the full suite fails 0 with total at least 1140 and skipped at most 20 (the measured G-1 baseline at `7ed9ec2dc5b16257c955fac804337e18401e0c66`: total 1140, failed 4, skipped 20).
- **C-20**: THE smoke deliverable SHALL add feature-namespaced checks `NEW S2@e6-generator-process-rules AC-4`, `NEW S2@e6-generator-process-rules AC-5`, `NEW S3@e6-generator-process-rules AC-7`, and `NEW S3@e6-generator-process-rules AC-8` (candidate-vs-stage-base confinement over the C-21 allowlist asserting a non-empty diff, re-anchored by later stages like its predecessors) that PASS on the candidate and FAIL on the stage base tree `7ed9ec2dc5b16257c955fac804337e18401e0c66`.
- **C-21**: THE candidate diff against stage base `7ed9ec2dc5b16257c955fac804337e18401e0c66` SHALL touch only: the three C-1 test files, `tests/test_generator_process_rules.py` (new), `smoke.sh`, `src/brain79/templates/{AGENTS,HARNESS_COMPACT,SCHEMA,SCHEMA_GENERAL,SKILL}.md`, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, `.agents/plugins/brain79/skills/brain79-wiki/SKILL.md`, `USER_GUIDE.md`, `docs/wiki-quality-reaudit-2026-12.md`, `specs/2026-12-generator-process-rules.md` plus `specs/evidence/2026-12-generator-process-rules/**`, and `.brain-79/**` via `session_commit`.
- **C-22**: THE candidate SHALL add 0 distillation scars, SHALL leave `pyproject.toml` and runtime `src/brain79/**/*.py` untouched in its tree diff, and SHALL keep every E1-E5 spec at `status: in_progress` (`main` untouched is a push-time constraint in Invariants, not a tree claim).

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Fixed-pair re-anchoring of the four tip-red tests, the C-3 snapshot test, and the three moving smoke checks (tests and smoke anchors only) | AC-1, AC-2, AC-3 | - |
| S2 | Six distillation rules codified in templates, generated copies, SCHEMA mirror, USER_GUIDE, and wiki synthesis | AC-4, AC-5, AC-6 | S1 |
| S3 | Independent re-audit package, frozen battery, and confinement proof on the final candidate | AC-7, AC-8 | S2 |

## Acceptance criteria (Given / When / Then)

### AC-1: three confinement tests assert the recorded candidate tree and stay green at any later HEAD

- **Verifies**: C-1, C-3, C-4, C-6
- **Method**: test
- **Test ref**: tests/test_bounded_retrieval.py::test_candidate_diff_confinement, tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement, tests/test_content_synchronization.py::test_candidate_diff_confinement, tests/test_generator_process_rules.py::test_reanchored_allowlists_match_stage_base; Hostile: moving-head

### AC-2: colon migration synthesis is proven against the recorded candidate tree

- **Verifies**: C-2, C-3, C-6
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_colon_migration_is_synthesis_preserving; Hostile: moving-head

### AC-3: foreign smoke confinement checks use the fixed pair and pass on the candidate

- **Verifies**: C-5, C-6
- **Method**: test
- **Test ref**: smoke.sh checks `NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, `NEW S3@e2--scars--roadmap AC-11`; Hostile: moving-head

### AC-4: every template and generated surface carries all six rule tokens in sync

- **Verifies**: C-7, C-8, C-9
- **Method**: test
- **Test ref**: tests/test_generator_process_rules.py::test_process_rule_tokens_present_in_every_surface; Hostile: missing-surface

### AC-5: normative SCHEMA mirror, USER_GUIDE subsection, and mechanism pointers are present

- **Verifies**: C-10, C-11, C-12, C-13
- **Method**: test
- **Test ref**: tests/test_generator_process_rules.py::test_schema_mirror_user_guide_and_mechanism_pointers; Hostile: pointer-missing

### AC-6: wiki synthesis is scar-free, drift-restamped, and confined to the named articles

- **Verifies**: C-14, C-15, C-22
- **Method**: test
- **Test ref**: tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed; Hostile: umbrella-ripple

### AC-7: re-audit doc covers H-01 to H-11 with verdicts and fresh evidence counts

- **Verifies**: C-16, C-17, C-18
- **Method**: test
- **Test ref**: tests/test_generator_process_rules.py::test_reaudit_doc_structure_and_evidence; Hostile: stale-evidence

### AC-8: final candidate is battery-green, confined, smoke-proven, and closes no spec

- **Verifies**: C-19, C-20, C-21, C-22
- **Method**: ci
- **Test ref**: smoke.sh checks `NEW S2@e6-generator-process-rules AC-4`, `NEW S2@e6-generator-process-rules AC-5`, `NEW S3@e6-generator-process-rules AC-7`, `NEW S3@e6-generator-process-rules AC-8`; ci battery in verification_commands; Hostile: scope-creep
