# Wiki quality improvement plan — autonomous multi-orchestration implementation

- **Source plan**: `docs/wiki-quality-audit-2026-12.md` (audit baseline `15f6185`; consolidated score 6.7/10; findings H-01..H-11).
- **Integration branch**: `feat/wiki-quality-plan-2026-12`, created from `main` at `3d0dbde` (audit doc committed, superseded readme audit removed).
- **Metacoordinator**: the top-level session (`opencode-go/muse-ember-1.1`, thinking `xhigh`). It spawns one subcoordinator per stage, never implements directly, and gates each stage with its own pair of adversarial reviewers before launching the next stage.
- **Merge policy**: stage branches merge into the integration branch only (never into `main`). `main` is touched only at the final user UAT, after the last stage passes metacoordinator review.
- **Approval delegation**: the project owner delegated approval in the triggering message ("nothing should be escalated to the user; maximum coordinator criteria"). Spec approvals under spec79 and squad gates run on coordinator criteria, recorded as owner delegation in every dossier. No intermediate user UAT exists; one final user UAT closes the whole plan.
- **ADR policy**: no initial ADR is untouchable. An ADR that no longer holds is superseded by a new ADR in the stage that demonstrates it.

## Roles per stage

- **Subcoordinator** (one per stage): same model and thinking as the metacoordinator (`--agent pi --model opencode-go/muse-ember-1.1 --effort xhigh`). It first authors the stage requirement with the spec79 skill (schema 2, priced protocol), then builds it with the squad79 skill as squad coordinator. It creates its stage branch from the integration branch and merges back only after its own QA passes.
- **Spec reviewers** (parallel pair, per spec79 pass): `opencode-go/deepseek-v4.1-flash` at `high` and `opencode-go/subq-savant-1.4-free` at `high`, both via `--agent pi`. Both review independently; the subcoordinator merges dispositions conservatively (union of patches; each pass stays within its priced budget; minors to the dossier only).
- **Squad verifiers** (parallel pair): same two models at `high`, fresh worktrees detached at the candidate SHA.
- **Squad QA** (parallel pair): same two models at `high`, black-box against the frozen commands and the stage acceptance criteria.
- **Metacoordinator reviewers** (parallel pair, after each stage): same two models at `high`, blind to the subcoordinator session. Verdict inputs: stage branch diff vs the integration branch, the frozen spec and its dossier ledger, squad state and raw logs, and the frozen verification battery re-run by the metacoordinator itself. A rejection blocks the next stage and spawns a fix subcoordinator on a fix branch from the stage branch.
- **Strict phase sequencing** (owner-flagged after E1 ran verifiers and QA concurrently): phases never overlap — spec reviewers, then freeze, then implementer, then verifiers, then fix cycles, then QA. QA reports gathered while verifiers are pending count as evidence only if the candidate does not change afterward; any candidate move invalidates them and QA re-runs. No squad stage is dispatched while spec or amendment reviewers are pending.

## Frozen verification battery (every stage, re-run by the metacoordinator)

1. `brain79 lint --strict` exits 0 with 0 errors and 0 warnings.
2. `brain79 ci-check --enforcement strict` exits 0.
3. Full `pytest -q`: non-decreasing totals vs the stage base, skipped delta <= 0 (squad `test_counts.sh` on coordinator-run captures only).
4. `tests/test_specs_governance.py` and the golden wiki blueprint test pass.
5. Distillation-scar regex over `.brain-79/{product,architecture,features,decisions,topics}/*.md` reports 0 new scars vs the stage base (0 absolute from stage E2 on).
6. Stage-specific decidable checks named in the frozen spec (measured before/after).

Baseline at integration-branch creation (verified by the metacoordinator on `main` `1cd400f`): full suite 1045 passed, 3 skipped; lint strict clean; ci-check strict clean; specs governance 8 passed. The audit's red-`main` finding (H-02) was already closed by `bd3a7c6` and `1cd400f`; stage E1 reconciles the surviving contract contradiction (ADR-019 vs spec79 schema 2) instead of re-fixing green gates.

## Stages

| Stage | Branch | Scope (audit refs) | Decidable exit evidence |
|---|---|---|---|
| E1: spec contract reconciliation | `feat/wiki-quality-e1-spec-contract` | Close H-02 residually: new ADR adopts the spec79 schema-2 contract (`spec_schema: 2`, `specs/evidence/<slug>/` dossiers, priced review) and supersedes/amends ADR-019 where it contradicts it; governance tests aligned to the adopted contract; verify no residual red gate (lint, ci-check, specs governance, golden blueprint, release-docs and public-readiness tests) on the reconciled tree | Battery 1-4 green; ADR-019 contradiction gone (grep checklist in spec); spec79 validator clean on every active spec |
| E2: scar eradication and roadmap compaction | `feat/wiki-quality-e2-scars-roadmap` | H-01, H-03: `append_only_distillation_scar` lint rule plus write-time anti-echo rejection of internal diagnostic substrings; purge every existing scar by integrating the substance into the owning `##` section; compact `architecture/roadmap-industrial-scale.md` (closed phases become pointers to `changelog/`, inter-section feature wildcard removed from its `applies_to`) | Scar regex = 0; roadmap < 17,400 B and not a ripple hub for feature edits; fixture scar fails `lint --strict`; echo write rejected |
| E3: product governance mechanisms | `feat/wiki-quality-e3-governance` | H-04, H-06 (product side), H-08, H-09, H-11 (product side): Guard C presence (error carries the real signature; governing article must contain it); `applies_to` forbidden on `type: decision` with migration path; inter-section wildcards forbidden on `roadmap*.md`; `near_byte_ceiling` warning at 85% of `MAX_ARTICLE_BYTES`; `coverage_exclude` in `SCHEMA.md` honored identically by `lint` and `stats`; `doctor` template/repo `SCHEMA.md` key and enum parity; lint text report never truncates silently; article-size rule unified between `lint` and `session_commit`; `.cache/` added to derived-state gitignore entries; sentence-case-after-colon fully normalized or linted; `doctor.py` docstring corrected to the real check count | Each mechanism has a negative and a positive test; ADR `applies_to` lint-fails; coverage metrics coincide; doctor parity warns on the current divergence and passes when synced |
| E4: bounded retrieval | `feat/wiki-quality-e4-retrieval` | H-07: 1-hop expansion deduplicated against selected articles, relevance-weighted instead of flat `50.0`, counted inside the orient budget; `top_n`/`--max-articles`/`--max` become hard caps (only explicit path-binding may select articles, and those count inside the cap); `context` user strings in English and scores monotonically ordered; the audit's 13 retrieval tasks frozen as regression tests | On the 13-task set: `orient --task` output <= 64,000 chars, article count <= cap, governing article for requested paths in the first two results, no unrelated graph ADRs displacing path governors |
| E5: content synchronization | `feat/wiki-quality-e5-content-sync` | H-05, H-06 (content side), H-08 (governance side), H-10: sync `ARCHITECTURE.md` and `USER_GUIDE.md` with current reality (live-counted CLI commands, `drift.lock`, hierarchical indexes, full module map, real `doctor` checks, English backlinks) keeping them governed; govern `src/brain79/templates/*.md` and `llms.txt`; decide and execute the single canonical changelog (`CHANGELOG.md` vs wiki `changelog/`, exactly one survives as canonical); canonical prose for phase-22 capabilities in each owning feature manual; documented signatures/constants in top modules raised to the spec's sampled floor; `supersedes:` populated (017->013, 020->001, 023->012, 024->008) with replaced ADRs marked `superseded`; one CLI count corpus-wide; roadmap latency figure corrected; `feature.version` semantics defined, recorded in an ADR, and stale `last_updated` values refreshed | Legacy-string grep = 0; templates and `llms.txt` in `drift.lock`; sampled signature coverage >= spec floor; supersession checklist green |
| E6: generator process rules and final verification | `feat/wiki-quality-e6-process-final` | Plan part (c) codified where future agents actually read it (managed `AGENTS.md` blocks, protocol templates, distillation guidance): synthesis-in-place or rejection; never paste tool output; strict layers (no ADR `applies_to`, no roadmap inter-section wildcards); Guard C is documentation with parameters; green-close or no close; metadata refreshed in the same commit. Then the full battery plus a fresh independent re-audit sampling of H-01..H-11 | Process rules present verbatim in every generated protocol surface (grep checklist); battery 1-6 green on the integration branch; re-audit verdict recorded |

## Coordinator decisions on the audit's open questions

1. **Spec contract**: adopt spec79 schema 2 and `specs/evidence/` (already the live reality after `1cd400f`); E1 supersedes the contradictory parts of ADR-019 with a new ADR.
2. **ADR `applies_to`**: hard prohibition in schema and lint, with a migration path for existing wikis (E3). ADRs connect through `related:` only.
3. **`top_n` semantics**: hard cap everywhere, including signal 1 and graph expansion; explicit path-binding selects articles but still counts inside the cap (E4 spec pins the exact decidable rule).
4. **`feature.version`**: E5 defines the semantics in an ADR (default proposal: version of the last material contract change, refreshed in the same commit as a material body change) and enforces what is mechanically decidable.
5. **Root docs**: synchronize and keep governed (E5). De-governing frozen-but-governed docs is the one option the audit rules out.

## Recorded deviations from the base skills

- **Dual parallel reviewers/QA**: spec79's priced protocol assumes one reviewer per pass; here both named models review every pass in parallel and dispositions merge by union. Budgets apply per reviewer; the stricter verdict wins.
- **Deferred spec closure**: squad79 closes a spec after final UAT; with no intermediate UAT, stage specs stay `in_progress` after their squad run and are closed in one batch at the final user UAT (E6), with the owner's motive recorded then.
- **Nested coordination**: the subcoordinator is itself an Orca worker that creates its own Orca run for spec79 reviews and the squad79 run. If nested spawn is refused, it fail-stops with a `worker_done` report; it never falls back to single-agent implementation.
- **Stage merge target**: squad79's feature branch is the stage branch; merging `--no-ff` into `feat/wiki-quality-plan-2026-12` replaces the usual main merge. `main` stays untouched until the final UAT.

## Acceleration rules from the E1–E4 performance review (effective E6)

Evidence: `docs/multi-orchestration-performance-review-2026-12.md` (E1–E4: ~17 h 07 m, USD 4,90, 97 sessions; spec convergence ≈40 % of wall time). E5 ran under the original mechanics and is not steered mid-flight. From E6 on:

- **Mechanical preflight gate**: before any spec reviewer is dispatched, the author records in the dossier a preflight run — contract line/char counts under caps, validator exit 0 on the draft, `bash -n` on every shell segment in Test refs, and a ripple/confinement simulation proving every umbrella edit the gate will demand is already authorized by a confinement clause. No dispatch with a red preflight.
- **Reviewer roster by pass**: pass 1 runs with a single reviewer (`subq-savant-1.4-free` high); `deepseek-v4.1-flash` high joins at pass 2, confirmatory rounds, amendment rounds, squad verification/QA pairs, and every meta-review. Pass budgets and union dispositions are unchanged where both review.
- **Split trigger**: a spec exceeding 40 C-items or 120 contract lines is split into two specs linked by `depends_on` before its first review round.
- **Round timebox**: at most 2 spec cycles per stage; a second saturated pass 1 goes straight to a split decision recorded in the dossier (no saturation-reset re-read). Amendments: at most 2 per stage, each with a root-cause line (`why this was absent from the frozen text`).
- **G0 edge-case checklist**: every implementer plan enumerates the burned patterns from E1–E4 (plain/annotated var extraction, renames, byte-preservation of untouched fields, force-skip paths, `.brain-79/`-prefixed paths, same-`session_commit` writes) each with its planned test.
- **Delta-scoped QA re-runs**: on fix cycles touching only docs or test prose, the QA pair re-verifies only the ACs named in the fix dispatch; the full universe re-verifies once on the final candidate. The coordinator never runs its smoke gate while workers are executing (load flakes).
- **Evaluation**: after E6, compare ledger rounds, amendments, verifier cycles, wall-clock, sessions, cost, and escaped defects against the E1–E4 baseline in the performance review before keeping or reverting any rule.

[Back to index](wiki-quality-audit-2026-12.md)
