---
type: topic
summary: evidence dossier for SPEC-202612-generator-process-rules: measured baselines, fixed-pair prototypes, ripple simulation, and adversarial review ledger
status: active
last_updated: 2026-12-22
---

# Dossier — SPEC-202612-generator-process-rules

## Problem and context

Stage E6 of `docs/wiki-quality-plan-implementation.md` (audit plan part (c), findings H-01 to H-11 for the re-audit). E1 to E5 are merged at integration tip `7ed9ec2dc5b16257c955fac804337e18401e0c66`; this stage branch is `feat/wiki-quality-e6-process-final`, branched at that tip with a clean tree. The acceleration rules from `docs/multi-orchestration-performance-review-2026-12.md` apply: mechanical preflight before any reviewer dispatch, single-reviewer pass 1, dual pass 2, split trigger, round timebox, G0 edge checklist, and delta-scoped QA.

Measured baseline on this tip (2026-12-22, coordinator-run):

- Full suite (`uv run pytest -q`, capture `/tmp/e6-baseline-full.log`): exit 1, `4 failed, 1116 passed, 20 skipped` (total 1140). The 4 failures are exactly the S1 targets: `test_candidate_diff_confinement` in E3/E4/E5 files plus `test_colon_migration_is_synthesis_preserving`. `bash scripts/check_test_totals.sh <capture>` prints `total=1140 passed=1116 failed=4 skipped=20` and exits 1.
- `uv run brain79 lint --strict` exits 0 and `uv run brain79 ci-check --enforcement strict` exits 0 on the clean tip.
- The three confinement tests currently diff their stage base against the moving working tree, so the metacoordinator docs commit `3db8821` (merged in `2c7268e`) and the restamp `7ed9ec2` break them at tip; the colon test reads live `.brain-79/` files and breaks on the roadmap line added by `7ed9ec2`.

### Evidence ledger

| Claim | Verbatim quote | Source |
|---|---|---|
| E4 confinement base is the E5 stage base `8a52d49` | `BASE_SHA = "8a52d494059c603ecac4e3c2392b494909cebcaf"` | tests/test_bounded_retrieval.py:559 |
| E5 confinement base is `8a52d49` | `STAGE_BASE_SHA = "8a52d494059c603ecac4e3c2392b494909cebcaf"` | tests/test_content_synchronization.py:380 |
| E3 confinement base is the E5 stage base `8a52d49` while its colon base stays `8c700af` | `E5_BASE_SHA = "8a52d494059c603ecac4e3c2392b494909cebcaf"` and `BASE_SHA = "8c700afcce240ba613eb79d02b99f7c5b15b1255"` | tests/test_product_governance_mechanisms.py:40 and :32 |
| Colon test reads live wiki files today | `candidate_text = (repo_wiki / rel).read_text(encoding="utf-8")` | tests/test_product_governance_mechanisms.py:1431 |
| Managed AGENTS block is rendered from the template file | `template_raw = (pkg_templates / "AGENTS.md").read_text(encoding="utf-8")` | src/brain79/core/init_project.py:202 |
| Compact harness block is rendered from the template file | `raw = (pkg_templates / "HARNESS_COMPACT.md").read_text(encoding="utf-8")` | src/brain79/core/harnesses/_delimited.py:22 |
| Skill file is rendered from the template file | `skill_template = (pkg_templates / "SKILL.md").read_text(encoding="utf-8")` | src/brain79/core/init_project.py:551 |
| Templates are governed by the project-upgrade manual | `src/brain79/templates/SCHEMA.md` listed under `features/project-upgrade-and-multi-harness-doctor.md` applies_to | .brain-79/features/project-upgrade-and-multi-harness-doctor.md:19 |
| USER_GUIDE is governed by current-state | `USER_GUIDE.md` listed under `architecture/current-state.md` applies_to | .brain-79/architecture/current-state.md:8 |
| Scar lint rule id exists in product code | `rule="append_only_distillation_scar"` | src/brain79/core/lint_organizational.py:1643 |
| Echo rejection rule id exists in product code | `rule="distillation_scar_echo"` | src/brain79/core/validation.py:302 |
| Guard C presence rule id exists in product code | `rule="guard_c_signature_missing"` | src/brain79/core/session_commit.py:451 |
| Moving smoke checks anchor at `8a52d49` against the working tree | `s1_ac10_base="8a52d494059c603ecac4e3c2392b494909cebcaf"` followed by `git diff --name-only "$s1_ac10_base"` with no second endpoint | smoke.sh:2198-2200 |

### Fixed-pair prototype (measured before drafting C-1 to C-5)

- Candidate `9728aef3d2149ff6c56cf8b09350e051fe0a6da5` is the E5 green-s4 commit (`squad/e5--content--sync-c8df39fb/green-s4`); its tree excludes the metacoordinator docs side of merge `2c7268e`.
- `git diff --name-only 8a52d49 9728aef` lists 39 paths; every allowlist at tip (E3 helper, E4, E5) admits all 39 (disallowed `[]` for all three, reproduced by a coordinator script over the tip regexes), and every protected diff over that pair is empty.
- The colon test logic replayed against `git show 9728aef:.brain-79/<rel>` with tip admitted-line lists yields zero failures, while replay against the E3 candidate `694479d` fails (the tip lists carry E5 admissions, so the E3-candidate pair cannot keep the tip claim).
- Therefore C-1 fixes the pair the tip tests already measure against, with allowlists byte-identical (C-3); reverting to original stage pairs would rewrite claims the tip code no longer states.

### Mechanical preflight record (acceleration gate, before any reviewer dispatch)

- Contract size: 22 C-items (split trigger is more than 40); Behavioral contract section 22 lines and 6989 chars at draft (split trigger is more than 120 lines; validator caps are 160 lines and 24000 chars); longest contract line 621 chars (cap 1000); Invariants section 4 lines (cap 25).
- Validator: `bash .../validate_spec.sh specs/2026-12-generator-process-rules.md --specs-root specs` exit recorded in Amendments after the run below; no dispatch while red.
- Shell segments: `bash -n smoke.sh` exit 0; every `verification_commands` entry parses under `bash -n` (each entry written to a temp file and checked); the only shell in Test refs is the `smoke.sh` check names in AC-3/AC-8, inside the already `bash -n` clean `smoke.sh`.
- Ripple/confinement simulation (scratch worktree at `7ed9ec2`, removed after): probe edits to `src/brain79/templates/SCHEMA.md` and `USER_GUIDE.md`, then `commit_session` with only the session-triage edit was rejected naming exactly `architecture/current-state.md`, `features/project-upgrade-and-multi-harness-doctor.md`, and `product/overview.md`; the full C-14 edit set (six articles including `SCHEMA.md`) returned `success: true` with `health_status: ok` and drift.lock restamped. Every umbrella edit the gate demands is therefore already authorized by C-14/C-21.
- Constants ledger is grep-generated in the table below and is regenerated after every patch round (script output, not hand prose).

### Constants ledger (grep-generated at preflight)

| Constant | Value | C-item | Grep hit in the spec file |
|---|---|---|---|
| fixed base | `8a52d494059c603ecac4e3c2392b494909cebcaf` | C-1 | `grep -c 8a52d494059c603ecac4e3c2392b494909cebcaf specs/2026-12-generator-process-rules.md` → 2 |
| fixed candidate | `9728aef3d2149ff6c56cf8b09350e051fe0a6da5` | C-1 | `grep -c 9728aef3d2149ff6c56cf8b09350e051fe0a6da5 specs/2026-12-generator-process-rules.md` → 3 |
| stage base | `7ed9ec2dc5b16257c955fac804337e18401e0c66` | C-3, C-19, C-20, C-21 | `grep -c 7ed9ec2dc5b16257c955fac804337e18401e0c66 specs/2026-12-generator-process-rules.md` → 4 |
| colon base | `8c700afcce240ba613eb79d02b99f7c5b15b1255` | C-2 | `grep -c 8c700afcce240ba613eb79d02b99f7c5b15b1255 specs/2026-12-generator-process-rules.md` → 2 |
| orient budget | `64000` | C-17 | `grep -c 64000 specs/2026-12-generator-process-rules.md` → 1 |
| signature sample | `N of 125` | C-17 | `grep -c 'N of 125' specs/2026-12-generator-process-rules.md` → 1 |

### Edge cases for the implementer plan (G0 checklist inputs)

- Plain/annotated var extraction and renames: the E3 helper signature change must keep the scratch rename test working in worktree mode (C-4); a rename-from-protected probe stays in the suite.
- Byte-preservation of untouched fields: SCHEMA mirror keeps frontmatter keys, dates, and the decision `applies_to` parenthetical untouched (C-10); allowlists and admitted-line lists stay byte-identical (C-3).
- Force-skip paths: wiki synthesis uses no `force_validation_skip`; a force-skipped commit is a confinement violation for C-14.
- `.brain-79/`-prefixed paths: candidate blobs are read as `git show <candidate>:.brain-79/<rel>` (C-2, C-4), never as bare wiki-relative paths.
- Same-`session_commit` writes: template, USER_GUIDE, and wiki edits land in one stage commit with one `session_commit` carrying all six C-14 articles (C-14, C-15), proven by the simulation above.
- Fixed-SHA confinement: no `HEAD` endpoint anywhere in C-1 to C-5 or in the new smoke checks; the E6 candidate confinement itself is a squad-gate diff against the stage base, not a permanent moving test (C-21).

## Alternatives considered

- Revert each confinement test to its original stage pair (E3: `8c700af..694479d`, E4: `f676b18..2ab7a80`): rejected because the tip allowlists and colon admitted lists already encode the E5 re-anchoring; the prototype above shows the colon lists fail against the E3 candidate, so reverting would rewrite those lists and lose recorded E4/E5 admissions.
- Add the metacoordinator docs paths to the three tip allowlists: rejected under the E5 erratum lesson; it weakens the historical claim exactly as the erratum did, instead of freezing the pair the allowlists already describe.
- Put the six rules only in templates and let generated copies drift: rejected because repo-root AGENTS/CLAUDE/cursor/copilot files and the installed skill are the surfaces future agents actually read; C-9 requires regeneration through the code paths that own them.
- Add a permanent E6 candidate-confinement pytest diffing stage base against HEAD: rejected because it recreates the moving-head defect S1 removes; confinement for E6 is a squad-gate and verifier diff (AC-8, Method ci), recorded in squad state, not a forever test.
- Write the re-audit as a wiki topic instead of `docs/`: rejected because the task pins `docs/wiki-quality-reaudit-2026-12.md` beside the 2026-12 audit it supersedes as evidence; a wiki article would also drag the roadmap umbrella into S3.

## Risks and rollback

- Template edits drift `features/project-upgrade-and-multi-harness-doctor.md` and USER_GUIDE edits drift `architecture/current-state.md`; mitigated by the simulated full edit set (C-14) proven green before dispatch.
- Generated-copy regeneration (`update-project` family) touches protocol files outside templates; confined by C-21 and checked byte-for-byte against rendered template blocks (C-9).
- The SCHEMA templates must keep the existing zero-occurrence sweep for the retired transition token (smoke and `test_handoff_removal.py`); new rule prose avoids that token.
- Re-audit signature recount (C-18) duplicates the E5 method in a new test; if the method drifts from E5, the recount and the E5 test can diverge — mitigated by pinning the method by reference to the E5 contract text, not a copy.
- Rollback: plain revert of the stage merge; no format, schema, or version change is introduced.

## Amendments

- Preflight measurement, recorded at the first freeze-bound draft: preflight applied; pass-1 outcome: under-budget (8 of 10 credits, no saturation).
- Mechanical preflight gate (2026-12-22): contract 22 C-items / 22 contract lines / 6989 chars at dispatch (under caps and split trigger; 8173 chars after the pass-1 patches below, still under every cap); validator exit 0 on this draft with `--specs-root specs` (run after this dossier was created, before dispatch, and re-run exit 0 after the pass-1 patches); `bash -n` exit 0 on `smoke.sh` and on every verification command segment; ripple simulation green as recorded above (partial rejected naming the three umbrellas, full set `success: true`). No reviewer was dispatched before this record.
- Approval delegation: the project owner delegated approvals to coordinator criteria (`docs/wiki-quality-plan-implementation.md` header, triggering message); no user escalation. Spec approval, squad gates, and this dossier record that delegation.

- 2026-12-22: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
## Adversarial review ledger

| Pass | Reviewer | Verdict | Blockers | Majors | Minors | Credits | Budget | Dispositions |
|---|---|---|---|---|---|---|---|---|
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 4 | 8 | 8 | 10 | PATCH(C-3);PATCH(C-5);PATCH(C-7);PATCH(C-9);PATCH(C-10);PATCH(C-14);PATCH(C-17);PATCH(C-19);PATCH(C-20);PATCH(C-22);PATCH(AC-1);PATCH(AC-8) |
- Baseline: lines=135; c-count=22

- Minor SP-5 (savant pass 1): C-5 fixed-pair wording conflicted with the AC-11 mechanism grep base; patched under PATCH(C-5) (changed/protected diffs keep `8a52d49..9728aef`, mechanism grep keeps `8c700af..9728aef`).
- Minor SP-6 (savant pass 1): skill copy is a whole file, not a delimited block, and regeneration paths were unnamed; patched under PATCH(C-9) (`brain79 update-project` plus `sync_agents_manifest`/compact adapters, whole-file equality for the skill copy).
- Minor SP-7 (savant pass 1): invariants said six templates while five are edited; patched in the same hunk batch (five edited, `INDEX.md` unchanged).
- Minor SP-8 (savant pass 1): G-1 baseline numbers undefined and active-spec validator set ambiguous; patched under PATCH(C-19) (total at least 1140, skipped at most 20, validators named in `verification_commands`). Coordinator correction: the `2026-12-opencode-mcp-harness.md` validator measured exit 1 live (legacy shape without schema keys), so it is outside the enumerated frozen-validator set and stays covered by the specs-governance registry test.
- Minor SP-9 (savant pass 1): date placeholders do not apply to the repo SCHEMA; patched under PATCH(C-10).
- Minor SP-10 (savant pass 1): ADR-028 version decision for edited manuals unstated; patched under PATCH(C-14) (all three already `version: 0.23.0`, refresh is a no-op).
- Minor SP-11 (savant pass 1): S1 slice label said tests only; patched in the slice table (tests and smoke anchors only).
- Minor SP-12 (savant pass 1): one-`session_commit` process claim is not tree-observable; patched under PATCH(C-14) (observable article set and scar count in the contract, receipt left to the squad gate).
| 2 | pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 1 | 3 | 2 | 6 | PATCH(C-5);PATCH(C-6);PATCH(C-7);PATCH(C-20) |

- Major SP-13 (deepseek pass 2, introduced-by SP-1): C-6 confined S1 to three test files plus smoke while AC-1 pinned the snapshot test in the new file; patched under PATCH(C-6) (new file admitted for the snapshot test only, S1 slice row updated).
- Minor SP-13 (savant pass 2, introduced-by SP-2): AC-8 subset check needs a non-empty-diff assertion to fail on the stage base; patched under PATCH(C-20).
- Minor SP-14 (savant pass 2): one C-7 token contains grep metacharacters; patched under PATCH(C-7) (tokens matched as literal substrings).
- Minor SP-15 (savant pass 2, introduced-by SP-5): C-5 overstated changed-file re-anchoring for the protected-only AC-10 checks; patched under PATCH(C-5).
| 2 | pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 0 | 0 | 6 | none |

## Closure checklist

- [ ] Closure motive: recorded at final UAT (E6 batch closure; this spec stays `in_progress` after E6)
- [ ] Evidence pruned at closure: none recorded yet
- [ ] Evidence remainder archived to specs/archive/2026-12-generator-process-rules/evidence/
- [ ] Dossier pointer resolves after archive move

[← Back to Index](../INDEX.md)
