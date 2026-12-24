---
type: topic
summary: evidence dossier for SPEC-202612-e7-residual-remediation: measured baselines, mechanical preflight, roster deviation, and adversarial review ledger
status: active
last_updated: 2026-12-23
---

# Dossier — SPEC-202612-e7-residual-remediation

## Problem and context

E7 remediation of the two independent probe findings against integration tip `23e6a72` (shared scope `~/Documents/GitHub/brain-79/.squad/wiki-quality-plan-2026-12/brief-e7-shared-scope.md`). Eight residuals R1-R8 are fixed exactly, with no merge anywhere and no inspection of the other lane.

Measured baseline on branch `experiment/e7-remediation-hy4` @ `23e6a72` (coordinator, 2026-12-23 UTC):

- `uv run brain79 lint --strict` exit 0; `uv run brain79 ci-check --enforcement strict` exit 0.
- `uv run pytest -q` exit 0: `1125 passed, 20 skipped` (total 1145, ~293 s, no cache); tip cached state cited in shared scope is 1142 passed / 3 skipped.
- ADR H1 patterns: 4 distinct shapes (`# ADR-NNN — ...`, `# ADR-NNN: ...`, `# Decision — ADR-NNN: ...`, `# ADR-NNN — Category — ...`), and `decisions/INDEX.md` places ADR-018/019 after ADR-028.
- Git-date sweep (`git log -1 --format=%cs -- <file>` > `last_updated`): 40 total non-raw files = 20 living non-changelog + 19 changelog + 1 `SCHEMA.md`; `architecture/roadmap-industrial-scale.md` is among the 20.
- Scar audit pattern recount: 0 at base; `.brain-79/architecture/defect-backlog.md:116` carries `(recorded by fix-s2-c1 / F-5)` mid-line, which the current anchored regex misses.
- `src/brain79/core/lint.py` contains 4 Spanish `... y N más ocultos` truncation lines; no other Spanish user-facing strings in lint/ci-check output.
- `.github/workflows/{ci,scale-smoke}.yml` have no `applies_to` target in `.brain-79/drift.lock` and are absent from `SCHEMA.md` `coverage_exclude`.
- `specs/2026-12-opencode-mcp-harness.md` is a pre-existing invalid schema-1 draft from `8a8d3ff` unrelated to this scope; validator exit 1 on that file is baseline, excluded from the active spec battery.

### Evidence ledger

| Claim | Verbatim quote | Source |
|---|---|---|
| Drift rule is info severity | `severity="info",` in `check_documentation_drift` | src/brain79/core/lint_organizational.py:916 |
| ci-check strict fails on drift | `elif len(drifted_articles) > 0 or lint_res.status == "WARNING"` | src/brain79/core/ci_check.py:753 |
| Lint strict key is absent from non-strict exits | `if parsed.strict or parsed.fail_on_warnings:` | src/brain79/cli/dispatch.py:529 |
| ADR-028 declares the intended lint boundary | `lint can enforce that the value is a valid semantic version and does not exceed the package version` | .brain-79/decisions/adr-028-feature-version-semantics.md:27 |
| Feature version is not validated today | `validate_frontmatter` checks type, enums, dates, applies_to, digest, count, unknown keys only | src/brain79/core/frontmatter.py:1428-1555 |
| Scar regex anchors `fix-s\\d` to line start | `r"^\s*(?:[-*+]\s*)?(SPEC-..."` and `r"|fix-s\d|release mechanics\b)"` | src/brain79/core/lint_organizational.py:1586-1591 |
| Mid-line process token in evergreen prose | `- **Status**: open — deferred backlog item, out of scope for `SPEC-021` (recorded by fix-s2-c1 / F-5).` | .brain-79/architecture/defect-backlog.md:116 |
| Spanish truncation strings | `lines.append(f"... y {len(broken_links) - MAX_REPORT_ITEMS} más ocultos")` | src/brain79/core/lint.py:421 |
| Index sorts by title string | `articles = sorted(by_section[section_name], key=lambda a: str(a.get("title", "")))` | src/brain79/core/navigation.py:487 |
| Living CLI label still says 24-command | `a strict subset of the 24-command CLI` | .brain-79/decisions/INDEX.md:29 |
| Coverage exclusion source universe | `load_active_schema()` populates `ActiveSchema.var coverage_exclude` | .brain-79/features/organizational-enforcement.md:148 |
| Package version | `__version__ = "0.23.0"` | src/brain79/__init__.py:1 |

### Mechanical preflight record (before first reviewer dispatch)

- Counts and caps: 17 C items (split trigger >40), 19 Behavioral contract lines (split trigger >120 lines), 129 total contract lines (validator cap 160; density advisory threshold 136), longest contract body line 525 chars (cap 1000), 6 Invariants lines (cap 25).
- Validator: `bash "~/.agents/skills/spec79/scripts/validate_spec.sh" specs/2026-12-e7-residual-remediation.md --specs-root specs` exit 0 on the completed draft, with the dossier present and every `context_refs` path resolving.
- Shell syntax: `bash -n` exit 0 on all `~/.agents/skills/spec79/scripts/*.sh`, all `~/.agents/skills/squad79/scripts/*.sh`, and `smoke.sh`; every `verification_commands` segment parses under `bash -n`.
- Ripple simulation (isolated scratch git worktree from `23e6a72`, removed after): a probe edit to `src/brain79/core/lint.py` followed by a single-article `commit_session` on `features/organizational-enforcement.md` was rejected with `Holistic update required: your session changes impacted governing/umbrella article(s) ['architecture/current-state.md', 'product/overview.md']`; adding those two articles returned `success: True`, `health_status: 'ok'`, `written_articles` = 3. S2 therefore synthesizes all umbrella ripple articles atomically in one `session_commit`.
- Mechanical counts above were taken before reviewer dispatch; the constants ledger below is grep-generated at preflight and regenerated after every patch round.
- Lane roster deviation recorded here and in squad `state.md`: coordinator and implementer are `pi` + `opencode-go/hy4-flash` at effort `high`; all reviewers (spec pass 1, spec pass 2, amendment rounds, 2 parallel squad verifiers, 2 parallel QA) are `pi` + `opencode-go/subq-savant-1.4-free` at effort `high` in distinct fresh sessions/worktrees. No other model reviews in Lane B.

### Constants ledger (grep-generated at preflight)

| Constant | Value | C-item | Grep hit in the spec file |
|---|---|---|---|
| refresh date | `2026-12-23` | C-7 | `grep -c 2026-12-23 specs/2026-12-e7-residual-remediation.md` → 2 |
| living article count | `20` | C-6, C-7 | `grep -c '20 living' specs/2026-12-e7-residual-remediation.md` → 1 |
| ADR count | `28` | C-4, C-5 | `grep -c '28' specs/2026-12-e7-residual-remediation.md` → 4 |
| package version ceiling | `0.23.0` | C-8, C-9 | `grep -c '0.23.0' specs/2026-12-e7-residual-remediation.md` → 1 |
| base sha | `23e6a72` | C-6, Invariants | `grep -c 23e6a72 specs/2026-12-e7-residual-remediation.md` → 2 |
| baseline pytest | `1125 passed / 20 skipped` | C-16 | `grep -c '1125 passed / 20 skipped' specs/2026-12-e7-residual-remediation.md` → 1 |

## Alternatives considered

- Promote `documentation_drift_suspected` globally to `error`: rejected because non-strict tiers must keep the existing info-only advisory behavior; C-1 confines promotion to `strict` at the single `collect_wiki_lint_results` site.
- Amend ADR-028 to remove the unimplemented enforcement claim (R4 alternative): rejected because ADR-028 already states the decidable outcome (semver format and not exceeding the package version); implementing the rule aligns code with the accepted ADR and avoids rewriting a recently accepted decision.
- Govern `.github/workflows/*.yml` by adding `applies_to` globs: rejected because it would create overlapping sibling targets and drift.lock churn for CI runner configuration that is not library source; C-14 declares the decidable `coverage_exclude` rule and records rationale in the living enforcement manual.
- Refresh all 40 git-newer files including changelogs: rejected because changelog `last_updated` records release chronology, and mass restamping would falsify release dates; C-6 excludes them with recorded rationale.

## Risks and rollback

- Risk: promoting drift to error under strict surfaces latent drift on the final tree. Mitigation: C-7 refreshes the 20 living articles and `session_commit` restamps drift.lock; frozen battery checks 0/0 on clean tree.
- Risk: widening the scar regex catches legitimate prose mentioning `fix-s<k>-c<n>` outside the purged token. Mitigation: preflight grep found exactly one occurrence corpus-wide (the R6 target); C-12 leaves SPEC/Phase anchored alternatives unchanged.
- Risk: ADR H1 normalization regenerates index entries and breaks link or scar checks. Mitigation: confined `session_commit` edits on frontmatter/H1/last_updated/summary only, with zero content loss and scar recount 0.
- Rollback: revert the single candidate commit on `experiment/e7-remediation-hy4`; no merge, push, or tag affects other branches.

## Amendments

- Mechanical preflight applied; pass-1 outcome: saturated (10 of 10 credits, 1 blocker and 3 majors, 4 PATCH tokens on distinct C items); saturation tripwire fired once, reset pass 1 dispatched in a fresh session.
- Pass-1 saturation (SP-1 through SP-4) root cause: the draft specified the desired code and wiki outcomes without authorizing the pinned existing test assertions that encode the base-state body identity, scar pattern literal, truncation string, and feature-manual restamp invariant.
- Second consecutive pass-1 saturation (round 2, SP-9 through SP-12) recorded as a protocol event: credits 10 of 10. Per the saturation tripwire, this cycle proceeds to pass 2 on that round boundary with `second-saturation-proceed`, unchanged pass-2 budget 6, and restricted-lines scope; freeze still requires a pass-2 PASS row.
- Amendment 1 (round 5, root cause: G2 S1 verifier blocker SPEC-1): after committing the approved spec and evidence directory, `tests/test_public_readiness.py::test_no_owner_absolute_paths_in_tree` failed on 8 tracked files carrying an owner-absolute home prefix. Redacted all tracked spec/evidence occurrences to `~` or `$HOME`, removed the owner-absolute shared-scope `context_refs` entry, and re-froze with a fresh savant@high PASS round (`review-round-5.md`); pre-refresh canonical hash 9c0f25dd69a545b91e309f0aaca94b7754e8f128299433550816cb93464b37bb, final frozen hash b04a43a5df2fd5036c02223655916fa14273ffe3d9650e04832e9c5df0b9126a.
- Roster deviation (experimental Lane B variable): no cross-model review in this lane; all reviewer roles are `pi` + `opencode-go/subq-savant-1.4-free` at effort `high` in distinct fresh sessions/worktrees, as pinned by the lane brief.

- 2026-12-23: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-23: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
## Adversarial review ledger

- Baseline: lines=129; c-count=17

| Pass | Reviewer | Verdict | Blockers | Majors | Minors | Credits | Budget | Dispositions |
|---|---|---|---|---|---|---|---|---|
| - | - | - | - | - | - | - | - | - |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 1 | 3 | 4 | 10 | 10 | PATCH(C-4);PATCH(C-7);PATCH(C-14);PATCH(C-17);PATCH(AC-8);PATCH(AC-9);saturation-reset;MINOR-TO-DOSSIER(SP-5);MINOR-TO-DOSSIER(SP-6);MINOR-TO-DOSSIER(SP-7);MINOR-TO-DOSSIER(SP-8) |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 1 | 3 | 5 | 10 | 10 | PATCH(C-7);PATCH(C-8);PATCH(C-16);PATCH(AC-9);second-saturation-proceed;MINOR-TO-DOSSIER(SP-13);MINOR-TO-DOSSIER(SP-14);MINOR-TO-DOSSIER(SP-15);MINOR-TO-DOSSIER(SP-16);MINOR-TO-DOSSIER(SP-17) |
| 2 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 1 | 4 | 2 | 6 | PATCH(C-7);MINOR-TO-DOSSIER(SP-14);MINOR-TO-DOSSIER(SP-15);MINOR-TO-DOSSIER(SP-16);MINOR-TO-DOSSIER(SP-19) |
| 2 | pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 0 | 0 | 6 | none |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 0 | 0 | 10 | none |

- Minor SP-5 (savant pass 1): the confined-edit list in C-7 named a roster-provenance item that edits no wiki article; recorded for post-pass-2 batch cleanup.
- Minor SP-6 (savant pass 1): the refresh-set exclusions gave a rationale for changelog articles but not for raw and handoff folders; recorded for post-pass-2 batch cleanup.
- Minor SP-7 (savant pass 1): the scar recount check did not name its audit pattern; recorded for post-pass-2 batch cleanup.
- Minor SP-8 (savant pass 1): the plain lint exit claim qualified drift by severity although strict tiers report drift as an error; recorded for post-pass-2 batch cleanup.
- Minor SP-13 (savant round 2): three evidence-ledger line numbers are stale; recorded for dossier-only correction at closure.
- Minor SP-14 (savant round 2): the C-4 body-identity wording should say body except the H1 line; recorded for post-pass-2 batch cleanup.
- Minor SP-15 (savant round 2): the confined-edit list in C-7 still names a roster-provenance item that edits no wiki article; recorded for post-pass-2 batch cleanup.
- Minor SP-16 (savant round 2): the AC-8 test ref name still mentions provenance although AC-8 now verifies workflow exclusion alone; recorded for post-pass-2 batch cleanup.
- Minor SP-17 (savant round 2): C-2 still qualifies the plain-lint claim by drift severity; recorded for post-pass-2 batch cleanup.
- Minor SP-19 (savant round 3): the C-16 parenthetical exclusion of the harness draft duplicates the verification-command list; recorded in the dossier backlog.

## Closure checklist

- [ ] Closure motive: <owner-supplied motive recorded at closure>
- [ ] Evidence pruned at closure: none recorded yet
- [ ] Evidence remainder archived to specs/archive/2026-12-e7-residual-remediation/evidence/
- [ ] Dossier pointer resolves after archive move
