---
type: dossier
summary: "evidence, alternatives, and review ledger for SPEC-202612-bounded-retrieval"
spec_id: SPEC-202612-bounded-retrieval
---

# Dossier — SPEC-202612-bounded-retrieval

## Problem and context

Stage E4 owns audit finding H-07 (bounded retrieval): `rank_context_articles` declares signal 1 unbounded, appends every 1-hop ADR expansion at a flat `50.0` above keyword scores, ignores `top_n`/`--max-articles` for both, and `orient --task` saturates or exceeds the 64,000-char budget while `context` prints partially Spanish, non-monotonic scores. E1–E3 are closed and merged; ADR-010/024 as evolved by ADR-026 stay in force except where C-28 supersedes their retrieval clauses. Live measurements by the subcoordinator at base `f676b18106a9442564d3a7ce6f956441660a0022` (clean tree, branch `feat/wiki-quality-e4-retrieval`, TF-IDF path, no `.cache/`): unscoped `orient` is 6423 chars; the 14 C-17 cases return rank counts at cap 1 of 1–13 and at cap 4 of 8–19 articles, `orient` at defaults spans 42641–63556 chars, `context --top-n 3` returns 4–18 entries with non-monotonic scores and Spanish strings on every case, and every pinned path governor already ranks first among primaries (signal 1 works; caps, weighting, and budget accounting do not). With a locally built FTS5 index the same cases shift keyword ranks materially (e.g. D2 polyglot feature falls to fourth), while signal-1 governors, cap violations, flat-`50.0` expansions, and Spanish output persist; C-18 therefore pins the regression set to the TF-IDF path fresh clones actually exercise, matching the audit limitation.

Reconstruction of the 13-task set (C-17): the audit replicas survive in `/tmp/wiki-audit/` on this machine. DeepSeek ran 5 tasks (T1–T5, verbatim in its §4 table); SubQ ran 8 path queries (0b paths-only plus 1–7, abbreviated Spanish task labels with full path lists in its §5 table); SubQ additionally documents the no-paths query `enforce sentence case in documentation headings` (case X, frozen as a supplementary 14th case, not counted in the 13). Path abbreviations (`lint.py`-style basenames) are expanded to the full `src/brain79/core/` paths the replicas' `applies_to` matching requires; measured reproductions above confirm these expansions recover the audit displacements (cap-1 count 13 on S3/S4/S5, adr-010-class hub expansions, governor-first signal 1). D1's audit-expected `handoff-continuity` article was retired by the session-transition removal (ADR-025), so C-21 pins no D1 governor; all other pinned governors are measured at this tip.

## Alternatives considered

- **Fix help text and keep unbounded signal 1** (the audit's open question 3 alternative): rejected; the plan row and coordinator decision 3 pin hard caps everywhere, and C-2 makes the shipped help true instead of rewording it around the defect.
- **Reserved expansion slots** (e.g. `ceil(N/4)` of the cap held for expansions): rejected; an arbitrary slot fraction lets a weakly linked hub ADR displace a strong keyword primary. C-7/C-9 instead merge one weighted ranking, so expansion survives only when `0.25 * source` under the `25.0` ceiling beats the primary tail, and the ceiling keeps every expansion below the `100.0` signal-1 floor (C-9).
- **Weighting without a ceiling** (`0.25 * S` alone): rejected; a source matching many patterns (S5 scores above 200) would emit expansions above `50.0` and could outrank a single-pattern governor, breaking the first-two guarantee. The ceiling is the decidable bound.
- **Expansion sources = all primaries**: rejected; C-6 limits sources to the first `N` primaries so a beyond-cap article cannot smuggle its decisions into the returned set.
- **Dedupe expansions only against the truncated primary list**: rejected; an ADR that is itself primary rank `N+3` would re-enter as a discounted expansion duplicate. C-8 excludes the whole primary candidate set.
- **Keeping the inactive-last tuple key**: rejected; final scores would no longer be monotonic in `context` text when an inactive tail article outscores the last active one. C-5 drops the key and keeps the existing `0.1` TF-IDF discount as the sole deprioritization (FTS5 branch untouched, primary scoring invariant).
- **Budget by fixed tail reserves** (today's 2000/220/1000 constants): rejected; manifest entry lengths vary with summary and `applies_to` lists, which is exactly how the audit case reached 64322. C-11 requires exact joined lengths for blocks, manifest entries, anchor pointer, and unread tail, with C-13 shedding as the decidable overflow rule.
- **Counting the foundational anchor inside `max_articles`**: rejected; the phase-21 anchor contract (exactly one anchor, suppressed from ranked duplicates and the unread tail) is a separate cold-start surface. C-3 pins it outside the ranked count but inside the byte budget, preserving `test_phase21_product_umbrella` behavior.
- **No new ADR** (manuals only): rejected under the plan ADR policy for clauses that no longer hold; C-27/C-28 confine the record to one new Class-1 article superseding only the named ADR-010/024 retrieval clauses.
- **Exercising the FTS5 path in regression tests**: rejected for the frozen set; fresh clones have no `.cache/fts5.sqlite3`, index freshness depends on local build state, and C-18 monkeypatches the path away for determinism. FTS5 behavior stays covered by `tests/test_phase22_fts5_index.py`, whose assertions are cap-compatible.

## Risks and rollback

- **Risk**: hard caps break the two tests that enshrine unboundedness (`test_ac_b3_orient_returns_all_seven_signal1_articles_untruncated`, `test_defect_1_adr_expansion_never_truncated_by_effective_max`). Mitigation: C-26/C-29 confine superseded-assertion edits to those two renamed functions, the two Spanish-string tests, and `test_orient_total_chars_respects_budget_with_manifest_overflow` in `tests/test_phase19_hierarchical_index.py`; the full suite (C-31) is the gate.
- **Risk**: pinned keyword governors (D2/D4/D5, C-21) shift when this stage edits the transitive-drift manual, whose pillar-5 rewrite changes its own keyword occurrences. Mitigation: path governors ride signal 1 (unaffected); keyword pins use `top_n=8` presence except D2's feature at `top_n=4`, and the implementer's red/green cycle verifies on the candidate wiki before any wiki edit lands.
- **Risk**: exact-length budget accounting changes which borderline articles inline versus manifest in existing oversized fixtures. Mitigation: C-24 pins the new fixture; existing slack assertions (`MAX + 10000`, `MAX + 16384`) remain satisfiable under the stricter bound.
- **Risk**: consumers relied on >N expansions surfacing governing ADRs. Mitigation: weighted expansions still surface within cap when their source is strong; ADR-027 records the semantic change for readers of ADR-010/024.
- **Rollback**: plain revert of the stage merge before first publication; no schema, format, or stored-state change is involved.

## Amendments

- Approval delegation, recorded verbatim from the triggering message through the metacoordinator: approvals delegated to coordinator criteria; the owner (`xilax79`) delegated spec approval to coordinator criteria, applied only through `close_spec.sh --to approved` after both reviewers pass. No intermediate user UAT exists.
- Delegated decisions recorded at authoring (coordinator criteria): hard cap beats help-text fix; merged weighted ranking with `25.0` ceiling beats reserved slots; inactive-last key removal for monotonic scores; anchor outside the ranked count but inside the byte budget; new ADR-027 confined to the superseded retrieval clauses; regression set pinned to TF-IDF with discovery frozen.
- Stage deviation recorded at authoring: the squad feature branch is the pre-created stage branch `feat/wiki-quality-e4-retrieval`, not a new `squad/<SLUG>` branch; the stage merges `--no-ff` into `feat/wiki-quality-plan-2026-12` only.
- Stage deviation recorded at authoring: this specification stays `in_progress` after the squad run; closure is deferred to the final user UAT in E6.
- AC bundling deviation recorded at authoring: several ACs bundle C items sharing one stage gate and one test file (the accepted E1/E2/E3 deviation); the spec79 validator accepts multi-token `Verifies`.
- Validator scope deviation recorded at authoring: validator-clean scope is this specification plus every other active non-frozen specification (C-33); the frozen legacy `specs/2026-12-opencode-mcp-harness.md` stays byte-identical per C-30 and its validator debt is recorded here by name as follow-up outside E4.
- preflight applied; pass-1 outcome: saturated (both reviewers spent 10/10 credits; the reset pass 1 saturated again on deepseek at 10/10 with savant at 8/10, so the cycle proceeds to pass 2 under the second-saturation rule)
- Dual-row ledger deviation recorded at pass-1 patching: one row per reviewer per pass instead of one combined row, because the union of distinct pass-1 findings (2 blockers, 4 majors = 16 credits) exceeds the single-row budget of 10; budgets apply per reviewer per the plan deviation. The `second-saturation-proceed` token sits on the savant pass-1 row to satisfy the validator's single-reviewer saturation model; both reviewers saturated pass 1, union patches were applied, and the reset pass 1 re-ran before pass 2.
- Second saturation protocol event: the reset pass 1 is recorded in its own rows below; if it saturates again the cycle proceeds to pass 2 on that boundary with `second-saturation-proceed` already carried from pass 1, and freeze still requires a pass-2 PASS row.
- Escalation decision after confirmatory pass 2 CHANGES (both reviewers, confined to C-11/C-13 wording): coordinator criteria choose a fresh cycle (new pass 1 on the patched text) over splitting the specification or accepting debt, because every finding is a decidable-wording defect with an identified fix and no scope growth; recorded here per the stop rule, no further patch round runs before this decision.
- Escalation decision after fresh confirmatory pass 2 split verdict (savant PASS; deepseek 1 major on the C-11 baseline phrase contradicting C-13): coordinator criteria choose a scoped cycle restricted to the C-11 alignment patch (E3 amendment-round precedent) over a third full cycle, because the sole open finding is a one-phrase cross-reference alignment with an identified fix; if the scoped pass 1 raises any major outside that alignment, the cycle escalates to a split/accept-debt decision before any further round.

Baseline measured by the subcoordinator at `f676b18106a9442564d3a7ce6f956441660a0022` on the clean stage branch before authoring (script re-run by the implementer must reproduce the red state): unscoped `orient` 6423 chars; per-case rank counts at caps 1/2/4/8 and orient chars — D1 9/10/19/24, 63318; D2 3/5/18/22, 63556; D3 4/6/8/22, 52099; D4 5/10/17/25, 58479; D5 5/5/14/21, 59958; S0b 11/11/11/11, 61157; S1 7/9/11/19, 59788; S2 7/9/14/19, 61200; S3 8/8/8/13, 42641; S4 13/13/13/20, 59770; S5 13/13/13/21, 59461; S6 3/3/11/18, 58913; S7 8/8/13/23, 61963; X 1/2/12/15, 56014; `context` top_n=3 entries 4–18, non-monotonic wherever keyword scores fall below 50.0, Spanish markers present on every case; FTS5-built rerun shifts keyword ranks (D1 top becomes adr-025 at 3.14, D2 polyglot feature fourth) while caps/Spanish/flat-50.0 defects persist.

- 2026-12-22: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-22: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
## Evidence ledger

| Claim | Verbatim quote | Source |
|---|---|---|
| The plan row pins dedupe, weighting, budget counting, and hard caps | `1-hop expansion deduplicated against selected articles, relevance-weighted instead of flat \`50.0\`, counted inside the orient budget; \`top_n\`/\`--max-articles\`/\`--max\` become hard caps` | docs/wiki-quality-plan-implementation.md:37 |
| The plan row pins the decidable exit evidence | `orient --task output <= 64,000 chars, article count <= cap, governing article for requested paths in the first two results` | docs/wiki-quality-plan-implementation.md:37 |
| Coordinator decision pins hard-cap semantics ownership | `\`top_n\` semantics\`: hard cap everywhere, including signal 1 and graph expansion; explicit path-binding selects articles but still counts inside the cap (E4 spec pins the exact decidable rule)` | docs/wiki-quality-plan-implementation.md:45 |
| The audit confirms unbounded signal 1 and flat 50.0 in code | `\`context.py:560\` declara «UNBOUNDED SIGNAL 1» y \`:616-619\` añade todas las expansiones 1-hop sin truncar con score fijo \`50.0\`` | docs/wiki-quality-audit-2026-12.md:93 |
| The audit measures saturation and one over-cap case | `\`orient --task\` consume 84–100% de los 64.000 caracteres en cualquier tarea (ya no selecciona, llena), un caso lo supera (64.322)` | docs/wiki-quality-audit-2026-12.md:93 |
| The audit measures caps having no effect | `\`--max-articles 1\|2\|4\|8\` no cambia el resultado (siempre 13 artículos en la consulta de SubQ)` | docs/wiki-quality-audit-2026-12.md:93 |
| The audit measures hub ADR displacement | `ADRs genéricos (\`adr-010\` en 8/8 consultas de SubQ) desplazan gobernantes reales` | docs/wiki-quality-audit-2026-12.md:93 |
| The audit confirms signal 1 governor accuracy to preserve | `el gobernante del path pedido aparece entre los dos primeros en las consultas con paths` | docs/wiki-quality-audit-2026-12.md:93 |
| The audit pins the bounded-expansion fix and its verification | `Acotar la expansión 1-hop: deduplicar contra seleccionados, ponderar por relevancia en vez de \`50.0\` fijo, contar su tamaño dentro del presupuesto y hacer que \`top_n\` acote de verdad` | docs/wiki-quality-audit-2026-12.md:130 |
| DeepSeek T1 verbatim task and the 64322 over-cap case | `T1 “Remove the handoff feature and its CLI commands”` … `64.322 (100,5 %)` | /tmp/wiki-audit/deepseek-v4.1-flash.md:159 |
| DeepSeek T2 verbatim task and expected governors | `T2 “Add a polyglot AST guard for public function signatures”` … `polyglot-ast-guards-and-stats, adr-022` | /tmp/wiki-audit/deepseek-v4.1-flash.md:160 |
| DeepSeek T3 verbatim task | `T3 “Fix CI check drift gate on a pull request”` | /tmp/wiki-audit/deepseek-v4.1-flash.md:161 |
| DeepSeek T4 verbatim task | `T4 “Migrate the wiki schema and hierarchical indexes”` | /tmp/wiki-audit/deepseek-v4.1-flash.md:162 |
| DeepSeek T5 verbatim task | `T5 “Author an external feature specification with requirements and acceptance criteria”` | /tmp/wiki-audit/deepseek-v4.1-flash.md:163 |
| SubQ S1 abbreviated task and path | `nueva regla de lint de cobertura` … `lint_organizational.py` | /tmp/wiki-audit/subq-savant-1.4-free.md:254 |
| SubQ S2 abbreviated task and path | `falsos positivos de drift transitivo` … `drift.py` | /tmp/wiki-audit/subq-savant-1.4-free.md:255 |
| SubQ S3 abbreviated task and path | `exponer nueva herramienta MCP` … `server.py` | /tmp/wiki-audit/subq-savant-1.4-free.md:256 |
| SubQ S4 abbreviated task and paths | `optimizar hot path de orient/context` … `orient.py, context.py` | /tmp/wiki-audit/subq-savant-1.4-free.md:257 |
| SubQ S5 abbreviated task and paths | `bump de versión y changelog` … `__init__.py, pyproject.toml` | /tmp/wiki-audit/subq-savant-1.4-free.md:258 |
| SubQ S6 abbreviated task and path | `locks en Windows` … `locks.py` | /tmp/wiki-audit/subq-savant-1.4-free.md:259 |
| SubQ S7 abbreviated task and paths | `cambiar el schema declarativo` … `frontmatter.py, SCHEMA.md` | /tmp/wiki-audit/subq-savant-1.4-free.md:260 |
| SubQ supplementary X query verbatim | `enforce sentence case in documentation headings` | /tmp/wiki-audit/subq-savant-1.4-free.md:264 |
| Signal 1 is unbounded in current code | `# UNBOUNDED SIGNAL 1: Never truncate deterministic path matches by top_n` | src/brain79/core/context.py:560 |
| Expansions append at flat 50.0 in current code | `final_results.append((50.0, adr_p, ["graph:1-hop ADR expansion"]))` | src/brain79/core/context.py:619 |
| Empty-wiki string is Spanish in current code | `return "No hay artículos válidos en la wiki para analizar."` | src/brain79/core/context.py:645 |
| Fallback header is Spanish in current code | `"⚠️ FALLBACK MODE (query sin keywords válidas)"` | src/brain79/core/context.py:678 |
| Ranked heading is Spanish in current code | `"## Artículos de máxima relevancia:"` | src/brain79/core/context.py:699 |
| The orient budget constant is 64000 | `MAX_ORIENT_INLINE_CHARS = 64_000` | src/brain79/core/orient.py:21 |
| Tail reserves are fixed approximations in current code | `_MANIFEST_ENTRY_RESERVE_CHARS = 220` | src/brain79/core/orient.py:23 |
| The governing manual still claims unbounded signal 1 | `\`rank_context_articles()\` preserves 100% of direct \`applies_to\` matches without \`top_n=4\` truncation` | .brain-79/features/transitive-drift-and-ripple-guards.md:59 |
| ADR-010 defines signal 3 as unweighted 1-hop pulling | `active linked decisions in \`decisions/\` are automatically pulled into context` | .brain-79/decisions/adr-010-orient-and-3-signal-context-ranking.md:41 |

## Constants ledger

Generated by grep from the contract file; regenerated after every patch round.

| Constant | Value | C-item | Grep hit in spec file |
|---|---|---|---|
| `64000` | 64000 | C-10 | C-10: `64000` |
| `8192` | 8192 | C-21 | C-21: `8192` |
| `0.1` | 0.1 | C-5 | C-5: `0.1` |
| `100.0` | 100.0 | C-22 | C-22: `100.0` |
| `50.0` | 50.0 | C-7 | C-7: `50.0` |
| `1` | 1 | C-19 | C-19: `1` |
| `3` | 3 | C-1 | C-1: `3` |
| `4` | 4 | C-1 | C-1: `4` |
| `1,2,4,8` | 1,2,4,8 | C-19 | C-19: `1,2,4,8` |

## Adversarial review ledger

| Pass | Reviewer | Verdict | Blockers | Majors | Minors | Credits | Budget | Dispositions |
|---|---|---|---|---|---|---|---|---|
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 3 | 0 | 10 | 10 | PATCH(C-4);PATCH(C-11);PATCH(C-12);PATCH(C-13);PATCH(C-17);PATCH(C-26);PATCH(C-29);saturation-reset |
- Baseline: lines=129; c-count=33
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 1 | 3 | 5 | 10 | 10 | PATCH(C-7);PATCH(C-10);PATCH(C-11);PATCH(C-12);PATCH(C-13);PATCH(C-16);PATCH(C-17);PATCH(C-25);PATCH(C-26);PATCH(C-29);PATCH(C-31);second-saturation-proceed |

- Minor SP-5: C-10 pointed at C-21 budget fixtures; patched to C-24 under PATCH(C-10).
- Minor SP-6: C-7 named a C-5 score; patched wording under PATCH(C-7).
- Minor SP-7: C-25 help substrings lacked the linked-decisions claim; patched strings under PATCH(C-25).
- Minor SP-8: fallback strings lived only in C-23; moved into C-16 under PATCH(C-16).
- Minor SP-9: C-31 G-1 baseline undefined; defined under PATCH(C-31).
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 5 | 1 | 10 | 10 | PATCH(C-4);PATCH(C-7);PATCH(C-11);PATCH(C-13);PATCH(C-25);PATCH(C-29);second-saturation-proceed |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 4 | 5 | 8 | 10 | PATCH(C-11);PATCH(C-13);PATCH(C-16);PATCH(C-18);PATCH(C-25);PATCH(C-26);PATCH(C-29) |

- Minor SP-14 (savant reset): C-29 rename parenthetical placement; patched under PATCH(C-29).
- Minor SP-15 (savant reset): C-26 respectively mapping; patched under PATCH(C-26).
- Minor SP-16 (savant reset): C-17 at 979/1000 chars; recorded, no patch (C-17 stable).
- Minor SP-17 (savant reset): C-16 atomicity and fallback trigger; trigger patched into C-16 under PATCH(C-16), atomicity split recorded as accepted debt (one item owns both `get_context` output branches, mirroring the single-function surface).
- Minor SP-18 (savant reset): C-13 zero-entry manifest framing; patched under PATCH(C-13).
- Minor SP-6 (deepseek reset): dossier Risks staleness; refreshed in Risks (dossier-only).
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 3 | 0 | 6 | 6 | PATCH(C-11);PATCH(C-13);PATCH(C-25) |
| 2 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 2 | 3 | 4 | 6 | PATCH(C-11);PATCH(C-13);saturation-reset |

- Minor SP-21 (savant pass 2): C-11 anchor reserve unqualified; patched via the anchor-suppression clause in C-13 under PATCH(C-13).
- Minor SP-22 (savant pass 2): C-17 at 979/1000 chars; recorded, no patch (C-17 stable).
- Minor SP-23 (savant pass 2): C-16 two-branch atomicity; recorded as accepted debt (see SP-17).
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 2 | 0 | 4 | 6 | PATCH(C-13) |
| 2 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 2 | 4 | 4 | 6 | PATCH(C-11);PATCH(C-13) |

- Minor SP-25 (savant confirmatory): C-11 anchor baseline unqualified; patched under PATCH(C-11).
- Minor SP-26 (savant confirmatory): C-13 overflow line at k=0; patched under PATCH(C-13).
- Minor SP-27 (savant confirmatory): C-13 shedding with no emitted entry; patched under PATCH(C-13) (first non-fitting candidate omitted, prefix semantics).
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 2 | 0 | 4 | 10 | PATCH(C-13);PATCH(C-23) |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 1 | 5 | 2 | 10 | PATCH(C-8);PATCH(C-11);PATCH(C-13) |

- Minor SP-29 (savant fresh): C-12 index-article skip; recorded, no patch (ranked snapshot already excludes index/SCHEMA paths, so no ranked index article can surface).
- Minor SP-30 (savant fresh): C-8 primary-set definition; patched under PATCH(C-8).
- Minor SP-31 (savant fresh): C-13 fit total omits unread tail; patched under PATCH(C-13) (same fix as deepseek fresh SP-1).
- Minor SP-32 (savant fresh): C-5 FTS5 inactive ordering; recorded as accepted debt (primary-score invariant keeps the FTS5 branch unchanged; TF-IDF discount is the pinned mechanism).
- Minor SP-33 (savant fresh): C-13/C-17 at per-line cap; recorded, no patch (C-17 stable at 979/1000).
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 1 | 0 | 2 | 6 | PATCH(C-11);PATCH(C-13) |
| 2 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 1 | 3 | 2 | 6 | PATCH(C-13);saturation-reset |

- Minor SP-35 (savant fresh pass 2): anchor in surfaced-set definition for section/pointer; patched under PATCH(C-13).
- Minor SP-36 (savant fresh pass 2): C-13/C-17/C-26 line headroom; recorded (C-13 restructured shorter in the patch; C-17/C-26 stable).
- Minor SP-37 (savant fresh pass 2): pointer baseline double-count; patched under PATCH(C-13) (pointer counted once in the total).
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 1 | 0 | 2 | 6 | PATCH(C-11) |
| 2 | pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 2 | 0 | 6 | none |

- Minor SP-38 (savant confirmatory): long lines at 994/979/951 chars; recorded, no patch (all within cap, stable).
- Minor SP-39 (savant confirmatory): overflow-line position when framing absent; recorded as accepted debt (emission order in C-11 already places manifest parts before the anchor).
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 0 | 0 | 10 | saturation-reset |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 0 | 0 | 10 | none |
| 2 | pi/opencode-go/deepseek-v4.1-flash@high; pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 0 | 0 | 6 | none |

| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 0 | 0 | 4 | 10 | PATCH(C-29);PATCH(C-34) |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 3 | 1 | 6 | 10 | PATCH(C-29);PATCH(C-34);PATCH(AC-8) |

- Minor SP-4 (savant amendment): AC-8 traceability for C-34; patched under PATCH(AC-8).
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 0 | 0 | 10 | none |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 2 | 0 | 10 | none |

- Minor SP-5 (savant amendment round 2): stale Amendment 1 paragraph; refreshed above.
- Minor SP-6 (savant amendment round 2): C-34 "add exactly" wording for already-allowed paths; recorded as accepted (regex allowlist addition is idempotent; deepseek PASSed the same text).
- Amendment 2 (spec-class finding at G3 smoke gate, coordinator record): three foreign-stage smoke checks (`NEW S1@e1-spec-contract AC-10`, `NEW S3@e2--scars--roadmap AC-10`, `NEW S3@e2--scars--roadmap AC-11`) fail HEAD by construction (bases f4ab5f6/8c700af predate E3/E4 legitimate changes) while every E4 check passes HEAD and fails REF; E3 C-43 is the repair precedent. C-35 re-anchors exactly those three checks to f676b18 with tags/descriptions verbatim, C-29 smoke clause extended, AC-8 verifies C-35; no other contract text changes. Scoped dual review plus re-freeze follow before the implementer smoke fix cycle.
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 2 | 0 | 8 | 10 | PATCH(C-35) |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 3 | 1 | 6 | 10 | PATCH(C-35);PATCH(AC-8) |

- Minor SP-4 (savant amendment 2): retained smoke descriptions still name prior bases; recorded as accepted (verbatim-descriptions precedent from E3 C-43; bases are code variables, descriptions are labels).
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 0 | 0 | 10 | none |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | CHANGES | 0 | 1 | 0 | 2 | 10 | PATCH(C-35) |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 0 | 0 | 10 | none |
| 1 | pi/opencode-go/subq-savant-1.4-free@high | PASS | 0 | 0 | 0 | 0 | 10 | none |
- Latitude tags in force at approval: none.
- Amendment 1 (spec-class finding at squad S4 battery, implementer blocked-s1.md): two frozen E3 tests in `tests/test_product_governance_mechanisms.py` (`test_candidate_diff_confinement` allowlist vs E3 base `8c700af`, `test_colon_migration_is_synthesis_preserving` admitted additions for the transitive manual) cannot pass under any E4 candidate, contradicting C-31 full-suite exit 0. C-29 is amended to admit confined edits to exactly those two functions plus the `_confinement_violations` helper they call (new C-34, v2 also requiring the E4 confinement allowlist to admit the E3 test file), AC-8 verifies C-34; no other contract text changes. A scoped dual review on the amendment lines plus re-freeze and re-approval under the recorded delegation follow before the implementer fix cycle resumes.
- Segment-boundary deviation recorded at freeze: the `saturation-reset` token on the scoped pass-1 deepseek PASS row marks the scoped-cycle segment boundary, and the scoped pass 2 is recorded as one combined PASS row (E3 shape) for the validator's two-pass-2-rows cap under the dual-reviewer row adaptation; no protocol saturation occurred on that row.

## Closure checklist

- [ ] Closure motive: <owner-supplied motive recorded at closure>
- [ ] Evidence pruned at closure: <pruned basenames sorted, or none>
- [ ] Evidence remainder archived to specs/archive/<spec-stem>/evidence/
- [ ] Dossier pointer resolves after archive move
