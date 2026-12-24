---
spec_schema: 2
spec_id: SPEC-202612-product-governance-mechanisms
title: Add product governance mechanisms for signatures, decisions, coverage, and size
kind: feature
status: in_progress
owner: xilax79
last_updated: 2026-12-21
dossier: specs/evidence/2026-12-product-governance-mechanisms/dossier.md
depends_on: [SPEC-202612-scar-eradication-roadmap-compaction]
superseded_by:
context_refs:
  - docs/wiki-quality-plan-implementation.md
  - docs/wiki-quality-audit-2026-12.md
  - .brain-79/decisions/adr-026-spec79-schema-2-contract.md
  - .brain-79/SCHEMA.md
  - src/brain79/core/session_commit.py
  - src/brain79/core/validation.py
  - src/brain79/core/lint_organizational.py
  - src/brain79/core/doctor.py
verification_commands:
  - uv run brain79 lint --strict
  - uv run brain79 ci-check --enforcement strict
  - uv run pytest -q tests/test_product_governance_mechanisms.py
  - uv run pytest -q tests/test_specs_governance.py
  - uv run pytest -q tests/test_transitive_drift_and_ripple.py::test_golden_wiki_blueprint_verification
  - uv run pytest -q tests/test_phase11_release_docs.py tests/test_public_readiness.py
  - uv run pytest -q
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-product-governance-mechanisms.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-phase-20-pypi-distribution.md --specs-root specs
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-spec-contract-reconciliation.md --specs-root specs
  - bash scripts/check_test_totals.sh
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high
  rounds: 14
frozen_sha256: 17567aae657c0dbb33fccf5c893c29a54703cb5e788f43875a325e55953aa3b1
---

# Add product governance mechanisms for signatures, decisions, coverage, and size

## Invariants and non-goals

- Retrieval bounds (E4), root-docs/content sync (E5), and generator process rules (E6) stay out of scope; no `schema_version`, package-version, or `main` change; nothing is pushed; rollback is a plain revert of the stage merge.
- All other spec files stay byte-identical (legacy opencode validator debt in dossier); this spec stays `in_progress` until the E6 UAT.

## Behavioral contract

- **C-1**: THE Python rendering of a top-level function SHALL be `def <name>(<params>)` plus ` -> <return>` iff a return annotation exists, where `<params>` follows Python order: posonly, positional, `*<vararg>` iff present else bare `*` iff kwonly exist, kwonly, `**<kwarg>` iff present, annotations and defaults omitted, `self`/`cls` retained.
- **C-2**: THE Python rendering of a changed or added method SHALL be `<Class>.<name>(<params>)` under C-1 (return suffix iff annotated); an added class with no method or `var` entries SHALL render `class <Class>`; a `var` difference SHALL render `<Class>.var <name>`, where `var` covers class-level annotated and plain assignments only — instance attributes and base-list-only changes SHALL NOT produce a required text.
- **C-3**: WHEN the inspector is not Python, THE rendering SHALL be its signature string with whitespace runs collapsed to one space and stripped.
- **C-4**: THE required-text set SHALL be sorted unique renderings of added and changed symbols only; removed symbols SHALL NOT be included, and a rename SHALL contribute only the new symbol.
- **C-5**: WHEN Python, THE presence predicate SHALL be: backtick-stripped whitespace-collapsed body matches `<name>\s*\(` (method optionally `<Class>.`-prefixed) with the segment captured by balanced-parenthesis scanning (nested-depth counting, quote-aware) to the matching `)`, split on top-level commas (bracket/quote-aware), each part stripped of leading `/`/`*`/`**` and cut at top-level `:` or `=` to its leading `\w+` (bare `*` and `/` parts ignored), equals the parameter names in Python order (posonly, positional, vararg, kwonly, kwarg); WHEN the required text is `class <Class>`, THE predicate SHALL be substring `class <Class>` in that body, and WHEN it is `<Class>.var <name>`, THE predicate SHALL be substring `<Class>.var <name>` only; WHEN non-Python, THE predicate SHALL be substring containment of the C-3 rendering in that normalized body.
- **C-6**: WHEN `verified_articles` finds a Guard C change, THE check SHALL NOT block if the change is not removed-only and every required text satisfies C-5 on the on-disk body; otherwise rule `verified_article_public_signature_changed` SHALL block or downgrade exactly as today, and removed-only changes on the verified-only path SHALL block or downgrade as today regardless of presence; WHEN the verified article is also in `writes`/`edits`, THE verified-path Guard C (including its removed-only clause) SHALL be skipped entirely, C-7 SHALL govern the `virtual_fs` body, and a removed-only change SHALL NOT block the write.
- **C-7**: WHEN a `writes`/`edits` article governs a target with non-empty required set, THE Pass 2a SHALL require C-5 per required text against the `virtual_fs` body: strict misses SHALL raise `guard_c_signature_missing`; balanced/advisory misses and force-skip misses SHALL go to downgraded warnings without aborting.
- **C-8**: THE Guard C miss message SHALL contain the governed target path and the first missing required text in sorted order (removed-only: first removed rendering); inspector-less paths and unresolvable baselines SHALL produce no requirement, preserving current no-check behavior.
- **C-9**: THE tests `test_guard_c_generic_prose_write_rejected` and `test_guard_c_documented_signature_write_passes` SHALL assert strict rejection naming the rendering for a prose-only touch, and acceptance once the body contains `def greet(name, greeting) -> str` for changed `greet(name, greeting)`.
- **C-10**: THE tests `test_guard_c_verified_article_already_documenting_passes`, `test_guard_c_method_rename_and_removal_rendering`, `test_guard_c_non_python_rendering`, `test_guard_c_writes_precedence_over_verified` SHALL assert C-6 acceptance, C-2/C-4 renderings, C-3/C-5 non-Python behavior, C-6 precedence (a both-written-and-verified article whose on-disk body is prose-only but whose new body documents the signature passes, and a removed-only both-path case passes under strict), C-5 class/`var` presence including plain-assignment and cross-class `var` cases (`Cache.var timeout` required, only `Other.var timeout` documented rejects), a nested-paren default (`f(a=(1, 2), b)`) acceptance case, and a verified-only removed-only strict block.
- **C-11**: WHEN `validate_frontmatter` receives `type: decision` with non-empty `applies_to` (existing predicate), THE validation SHALL raise rule `decision_applies_to_forbidden`; absent, empty-list, or `None` SHALL NOT raise.
- **C-12**: WHEN lint scans a `type: decision` article with non-empty `applies_to`, THE issues SHALL include `decision_applies_to_forbidden` at severity `error` naming the path, so `lint --strict` fails on such a fixture.
- **C-13**: WHEN `migrate_wiki` prepares frontmatter for a `type: decision` article (before Paso D staging), THE `applies_to` key SHALL be removed, `related` SHALL stay byte-identical, Paso D SHALL drop its `drift.lock` entry, and a second pass SHALL report no change for it.
- **C-14**: THE tests `test_repository_decisions_have_no_applies_to` and `test_decision_applies_to_rejected_at_write_and_lint` SHALL assert: no candidate `.brain-79/decisions/` article declares `applies_to`; ADR-010..013 `related` equals base `8c700afcce240ba613eb79d02b99f7c5b15b1255`; one fixture ADR is rejected by `validate_frontmatter`, by `session_commit`, and by lint.
- **C-15**: WHEN lint scans an article whose basename lowercased starts with `roadmap`, THE issues SHALL include `roadmap_inter_section_wildcard` at severity `error` per `applies_to` pattern whose `section_wildcard_dir` is not `None` and differs from the article's own section.
- **C-16**: THE test `test_roadmap_inter_section_wildcard_lint` SHALL assert C-15 for `architecture/roadmap-x.md` governing `.brain-79/features/*.md`, and no `roadmap_inter_section_wildcard` issue for own-section `.brain-79/architecture/*.md`, for a roadmap governing only explicit path `docs/wiki-quality-plan-implementation.md`, or for a non-roadmap architecture article governing features.
- **C-17**: THE constants `ARTICLE_SIZE_EXEMPT_DIRS` (exactly `decisions`, `changelog`, `handoffs`, `_raw`, `.locks`) and `NEAR_ARTICLE_BYTES_THRESHOLD` (exactly `17408`) SHALL be declared once in `validation.py`; `check_article_atomicity` and `validate_article_content` SHALL share one predicate: exempt iff top dir in that set, index/`SCHEMA.md`, or inactive status/stability; migration Paso B SHALL consume the same set for its oversized check.
- **C-18**: WHEN non-exempt and over 400 lines or 20480 bytes, THE lint issue SHALL be `article_too_large` severity `warning` and the write SHALL reject with rule `article_too_large`, except the existing monotonic-reduction allowance SHALL remain validation-only.
- **C-19**: WHEN a `decisions/` article exceeds 20480 bytes, THE write SHALL accept and lint SHALL emit no `article_too_large`; THE test `test_unified_size_rule_exempts_decisions_everywhere` SHALL assert both on one fixture ADR.
- **C-20**: WHEN non-exempt and at least 17408 and at most 20480 bytes, THE lint issues SHALL include `near_byte_ceiling` severity `info` naming the byte count and the constant values 17408 and 20480 (bytes only, never when the byte ceiling is exceeded; a line-only `article_too_large` may co-occur at exactly 20480 bytes); a write at 17408 bytes SHALL be accepted.
- **C-21**: THE test `test_near_byte_ceiling_boundary` SHALL assert the info issue at exactly 17408 bytes, none at 17407, and none on the candidate repository wiki.
- **C-22**: WHEN `load_active_schema` parses `SCHEMA.md`, THE `coverage_exclude` key SHALL populate `coverage_exclude` (string list, default empty) and `coverage_exclude_present`; non-list or non-string items SHALL raise `SchemaConfigError` rule `schema_config_invalid`; absent SHALL yield `([], False)`.
- **C-23**: THE exclusion predicate SHALL act only when `coverage_exclude_present`: patterns ending `/**` match by directory prefix, others by `match_applies_to_pattern`, and any path under an ancestor strictly below project root containing `.brain-79` is excluded; absent key SHALL exclude nothing.
- **C-24**: ONE shared helper SHALL compute the source-coverage universe for `check_uncovered_source_files` and `compute_stats`: candidates are `SOURCE_CODE_EXTENSIONS` paths excluding wiki prefix, `.git/`, `tests/`, `test/`, `scripts/`, `.venv/`, `node_modules/`, test basenames, and C-23 exclusions; governed means matched by articles outside `INACTIVE_STATUSES`; stats fields `total/governed/ungoverned_workspace_files` and `coverage_pct` SHALL report over exactly this universe.
- **C-25**: WHEN lint runs on the candidate, THE `uncovered_source_files` paths SHALL equal exactly `benchmarks/__init__.py`, `benchmarks/anti_rot/contracts/__init__.py`, `benchmarks/anti_rot/contracts/runner.py`, `benchmarks/anti_rot/contracts/specs.py`.
- **C-26**: WHEN stats runs on the candidate, THE coverage SHALL report `ungoverned_workspace_files` exactly `4` with governed plus ungoverned equal to total over the C-24 universe; THE tests `test_coverage_exclude_absent_key_behaves_as_today`, `test_coverage_exclude_present_excludes_fixture_and_nested`, `test_coverage_exclude_invalid_shape_rejected`, and `test_coverage_parity_lint_and_stats_on_repository` SHALL assert C-23 fixtures (including invalid-shape rejection and empty-list acceptance), C-24 absent-key scope, and C-25/C-26 parity.
- **C-27**: WHEN `doctor` evaluates `protocol_sync` on a software wiki with repo `schema_version` equal to the template's, THE presence set of canonical keys `{profile, schema_version, index_layout, unknown_key_policy, enforcement, foundational_anchor_severity, coverage_exclude}` SHALL equal the template's (values SHALL NOT be compared except the `schema_version` equality gate and C-28 enum cells; `coverage_exclude` values may differ; `last_updated` and non-canonical keys ignored); divergence SHALL degrade `protocol_sync` to at least `warning` naming each divergent key, with no extra `DoctorCheck`.
- **C-28**: WHEN the C-27 gate applies, THE whitespace-normalized `Allowed Enums` cell per directory common to both quick-navigation tables SHALL match, and any difference SHALL degrade `protocol_sync` naming directory and field.
- **C-29**: THE repository `.brain-79/SCHEMA.md` SHALL gain `enforcement: strict`, `coverage_exclude: [benchmarks/anti_rot/fixture/**]`, the template-identical `product/` enum cell, and optional-fields prose excluding `applies_to` for decisions; `templates/SCHEMA.md` SHALL gain `foundational_anchor_severity: info` and `coverage_exclude: []`; no other template SHALL change.
- **C-30**: THE tests `test_doctor_schema_parity_warns_on_divergence_and_passes_when_synced` and `test_doctor_protocol_sync_ok_on_repository` SHALL assert missing-`enforcement` and changed-`product/`-enum fixtures warn by name, a synced fixture is `ok`, and the repository `protocol_sync` check is `ok` (no other category asserted).
- **C-31**: THE `run_doctor` docstring SHALL state `9-point` and NOT `7-point`; THE test `test_doctor_docstring_states_nine_point` SHALL assert both on the live docstring.
- **C-32**: WHEN the text lint report renders an organizational severity section over 50 issues, THE report SHALL append exactly `+<n> more` (n = count − 50) after entry 50, and nothing at or below 50; other report sections SHALL stay unchanged.
- **C-33**: THE test `test_lint_report_plus_n_more_line` SHALL assert `_format_report` with 57 infos contains `Info (57)` and `+7 more`, and with 50 infos contains no `more` line.
- **C-34**: THE tuple `DERIVED_STATE_GITIGNORE_ENTRIES` SHALL contain `.cache/`; `sync_wiki_gitignore` SHALL add it to existing files lacking it preserving lines and `!drift.lock` order, and fresh inits SHALL include it.
- **C-35**: WHEN `doctor` evaluates `derived_state_tracking`, THE check SHALL warn naming `.cache/` for tracked `<wiki_rel>/.cache/` paths or a missing `.cache/` entry in a `.gitignore` (missing file counts as missing entry inside Git); a missing `.gitignore` outside Git SHALL keep today's skipped-ok.
- **C-36**: THE test `test_cache_gitignore_entry_and_doctor_coverage` SHALL assert C-34 repair and fresh-init, C-35 warning on a fixture lacking `.cache/`, and `.cache/` in candidate `.brain-79/.gitignore`.
- **C-37**: WHEN `normalize_bullet_colons` processes a bullet/numbered bold-label colon line outside fences, THE core of the first token after the colon (leading letters with internal hyphens and optional `'s`) SHALL be lowercased in full unless the core without possessive is in `{Python, Linux, macOS, Docker, Stripe, FastMCP, Tree-sitter}` or any hyphen-separated segment of that core is in that set, the core letters are all-caps (at least 2), the core is a single letter, the next two whitespace tokens both start uppercase, or the core does not start with a letter; colon outside bold; fenced lines unchanged.
- **C-38**: WHEN bullet lines matching `^\s*[-*+]\s+\*\*[^*]+\*\*:\s+` (fences masked; excluding `INDEX*.md`, `SCHEMA.md`, `_raw/`, `handoffs/`, `.locks/`, `.cache/`) whose first token WOULD change under C-37 are counted at base `8c700afcce240ba613eb79d02b99f7c5b15b1255`, THE count SHALL be 98 lines in exactly 23 articles, and at the candidate SHALL be 0.
- **C-39**: THE tests `test_repository_wiki_has_no_capital_after_bullet_colon` and `test_colon_migration_is_synthesis_preserving` SHALL assert C-38 base count 98/23 from the git base tree and candidate zero, and per C-38 article base-to-candidate line equality after removing `last_updated` and any `applies_to` block from both and applying C-37 to base lines (`pytest.skip` if base unresolvable).
- **C-40**: WHEN ripple or Guard C demands an umbrella edit from this stage, THE edit SHALL be confined to clauses inside the owning `##` section plus `last_updated`, in the same `session_commit` call; any `.brain-79/` article may receive it.
- **C-41**: WHEN any `.brain-79/` change lands, THE change SHALL go only through `brain79_session_commit` or `brain79 migrate --apply`, integrated in the owning `##` section with `last_updated` refreshed (migration frontmatter/lock changes excepted), and THE coordinator SHALL record outcome, articles, and paths in `.squad/<SLUG>/state.md` before the git commit and the new SHA after.
- **C-42**: WHEN diffed from `8c700af`, THE changed paths SHALL be confined to `src/brain79/core/{validation,frontmatter,lint,lint_organizational,doctor,init_project,migration,session_commit,stats}.py`, `src/brain79/core/ast_guards/{python_inspector,orchestrator,treesitter_inspector}.py`, `src/brain79/templates/SCHEMA.md`, `src/brain79/cli/dispatch.py` + `src/brain79/__main__.py` (7-point->9-point strings only), `tests/test_product_governance_mechanisms.py`, superseded-assertion edits in `tests/{test_session_triage_and_handoff_ergonomics,test_phase15_stats,test_project_upgrade_and_doctor,test_phase2_orient_and_graph,test_phase21_product_umbrella,test_cli}.py`, archetype-4 step-10 prose touch in `scripts/run_battle_gauntlet.py`, `benchmarks/scale/anchor/repo/.brain-79/` anchor mirror (ADR/roadmap scoping), `smoke.sh` (C-43), spec/evidence, `.brain-79/SCHEMA.md`, `.brain-79/.gitignore`, and `.brain-79/` paths via `session_commit`/`migrate --apply` incl. lock/indexes.
- **C-43**: THE `smoke.sh` changes SHALL be confined to additive NEW-tagged blocks plus exactly three Amendment 2 repairs with check tags and descriptions preserved verbatim and every other pre-existing line byte-identical to base `8c700af`: (1) s21_ac6 past-timestamp touch of the features fixture, (2) e2s3_ac10 re-anchored to base `8c700af` with the C-44 protected list (anticipatory of C-29), (3) e2s3_ac11 re-anchored to base `8c700af` with the C-42 allowlist and C-44 protected diff, lint_organizational inclusion kept.
- **C-44**: WHEN the same diff is taken, THE diff SHALL be empty for `specs/2026-12-opencode-mcp-harness.md`, `specs/TEMPLATE.md`, other `specs/` files outside this spec/evidence, `specs/archive/`, `pyproject.toml`, `CHANGELOG.md`, `src/brain79/templates/SCHEMA_GENERAL.md`, and unlisted `src/brain79/` modules.
- **C-45**: WHEN the frozen battery runs at the candidate, THE exits SHALL be 0 for `lint --strict` (0 errors, 0 warnings), `ci-check --enforcement strict`, specs governance, golden blueprint, release-docs, public-readiness, and full `uv run pytest -q`.
- **C-46**: THE script `scripts/check_test_totals.sh` no-argument mode SHALL exit 0 under existing thresholds `total >= 1048`, `skipped <= 20`, `failed/errors/xfailed/xpassed = 0`.
- **C-47**: WHEN the validator runs on this spec, the E2 spec, `specs/2026-12-spec-contract-reconciliation.md`, and `specs/2026-12-phase-20-pypi-distribution.md`, THE exit SHALL be 0 each; the legacy opencode spec is excluded by name under C-44 with debt recorded in the dossier.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Guard C presence, decision prohibition and migration mechanism, roadmap lint, unified size and near-ceiling | AC-1, AC-2, AC-3, AC-4, AC-5 | - |
| S2 | Doctor SCHEMA parity, lint `+N more`, docstring correction | AC-6, AC-7 | S1 |
| S3 | Coverage mechanism and repo parity, `.cache/` mechanism, sentence-case normalization and all repository migrations | AC-8, AC-9, AC-10 | S2 |
| S4 | Frozen battery, confinement, frozen-surface and validator proof | AC-11 | S3 |

## Acceptance criteria (Given / When / Then)

### AC-1: prose-only writes fail Guard C, documented signatures pass
- **Verifies**: C-1, C-4, C-5, C-7, C-8, C-9
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_guard_c_generic_prose_write_rejected, tests/test_product_governance_mechanisms.py::test_guard_c_documented_signature_write_passes; Hostile: cosmetic-touch
### AC-2: verified Guard C honors documented articles across symbol kinds
- **Verifies**: C-2, C-3, C-6, C-8, C-10
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_guard_c_verified_article_already_documenting_passes, tests/test_product_governance_mechanisms.py::test_guard_c_method_rename_and_removal_rendering, tests/test_product_governance_mechanisms.py::test_guard_c_non_python_rendering, tests/test_product_governance_mechanisms.py::test_guard_c_writes_precedence_over_verified; Hostile: symbol-evasion
### AC-3: decisions reject applies_to at write and lint, migration strips it
- **Verifies**: C-11, C-12, C-13, C-14
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_decision_applies_to_rejected_at_write_and_lint, tests/test_product_governance_mechanisms.py::test_repository_decisions_have_no_applies_to; Hostile: hub-revival
### AC-4: roadmap wildcards across sections fail lint
- **Verifies**: C-15, C-16
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_roadmap_inter_section_wildcard_lint; Hostile: layer-bypass
### AC-5: one size predicate, near-ceiling info at the boundary
- **Verifies**: C-17, C-18, C-19, C-20, C-21
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_unified_size_rule_exempts_decisions_everywhere, tests/test_product_governance_mechanisms.py::test_near_byte_ceiling_boundary; Hostile: exemption-drift
### AC-6: doctor parity warns on divergence and passes when synced
- **Verifies**: C-27, C-28, C-30, C-31
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_doctor_schema_parity_warns_on_divergence_and_passes_when_synced, tests/test_product_governance_mechanisms.py::test_doctor_docstring_states_nine_point; Hostile: phantom-sync
### AC-7: lint text report shows the hidden remainder count
- **Verifies**: C-32, C-33
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_lint_report_plus_n_more_line; Hostile: silent-truncation
### AC-8: coverage excludes collapse false positives and lint equals stats
- **Verifies**: C-22, C-23, C-24, C-25, C-26
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_coverage_exclude_absent_key_behaves_as_today, tests/test_product_governance_mechanisms.py::test_coverage_exclude_present_excludes_fixture_and_nested, tests/test_product_governance_mechanisms.py::test_coverage_exclude_invalid_shape_rejected, tests/test_product_governance_mechanisms.py::test_coverage_parity_lint_and_stats_on_repository; Hostile: denominator-split
### AC-9: cache gitignore entry repairs installs and doctor covers it
- **Verifies**: C-34, C-35, C-36
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_cache_gitignore_entry_and_doctor_coverage; Hostile: untracked-cache
### AC-10: colon normalization lands corpus-wide without rewriting synthesis
- **Verifies**: C-29, C-30, C-37, C-38, C-39, C-40, C-41
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_repository_wiki_has_no_capital_after_bullet_colon, tests/test_product_governance_mechanisms.py::test_colon_migration_is_synthesis_preserving, tests/test_product_governance_mechanisms.py::test_doctor_protocol_sync_ok_on_repository; inspection of session-commit records in squad state; Hostile: silent-rewrite
### AC-11: battery, confinement, and validator scope stay green
- **Verifies**: C-42, C-43, C-44, C-45, C-46, C-47
- **Method**: test
- **Test ref**: tests/test_product_governance_mechanisms.py::test_candidate_diff_confinement; ci battery in verification_commands; Hostile: scope-creep
