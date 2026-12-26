---
spec_schema: 2
spec_id: SPEC-202612-wiki-commit-sync
title: Commit-time wiki sync hook with bidirectional drift checks and upgrade path
kind: feature
status: in_progress
owner: xilax79
last_updated: 2026-12-26
dossier: specs/evidence/2026-12-wiki-commit-sync/dossier.md
depends_on: []
superseded_by:
context_refs:
  - src/brain79/core/init_project.py
  - src/brain79/core/doctor.py
  - src/brain79/core/drift.py
  - src/brain79/core/frontmatter.py
  - src/brain79/templates/AGENTS.md
  - src/brain79/templates/HARNESS_COMPACT.md
  - src/brain79/templates/SKILL.md
verification_commands:
  - bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-wiki-commit-sync.md --specs-root specs
  - bash scripts/dev-test.sh tests/test_wiki_commit_sync_hook.py
  - bash scripts/dev-test.sh tests/test_git_hook.py tests/test_project_upgrade_and_doctor.py tests/test_generator_process_rules.py tests/test_handoff_removal.py tests/test_init_project.py tests/test_phase17_merge_migrate_doctor.py
adversarial:
  status: passed
  reviewer: pi/opencode-go/deepseek-v4.1-flash@high
  rounds: 9
frozen_sha256: d81d03605cfa81f53ba3bb088690f2c4c81ad6deea9c98a86c53634a9b948418
---

# Commit-time wiki sync hook with bidirectional drift checks and upgrade path

## Invariants and non-goals

- Closed-world contract: behaviors, helper structure, and diagnostic wording not constrained by Invariants or C-1..C-16 are implementation latitude.
- Out of scope: hook-authored prose, auto-commit or amend, pi or harness tool-call interception, changes to the squad79 repository, CI workflow changes, INDEX auto-regeneration or auto-staging, and linked Git worktrees where `.git` is a file rather than a directory; no new CLI subcommand, MCP tool, or public top-level function in `src/brain79/core/drift.py` is introduced.
- The hook's new stale-set code path never writes or modifies files, never refreshes `.brain-79/drift.lock` digests, never stages files or creates commits, and never regenerates or stages `.brain-79/INDEX.md`; the unchanged C-1 lint command retains its existing lock-file behavior.
- The existing `.brain-79` lint direction keeps its role: added, copied, modified, or type-changed wiki markdown or `drift.lock` paths matched from NUL-delimited unquoted enumeration still trigger `brain79 --project-root . lint --strict` first, and the env bypass does not affect it.
- A locally-modified or third-party Git hook is never overwritten by init or update-project.
- A force commit flag is never documented in hook output outside article_path or governed path names on stale article lines or in policy templates; non-commit CLI flags using --force remain allowed.
- Projects without `.brain-79/drift.lock` stay unaffected by the new stale-set check, which is a no-op there; projects without the hook run no hook check and doctor reports missing when `.git` exists; deleting `.brain-79/drift.lock` is an accepted coverage gap outside both hook branches.

## Behavioral contract

- **C-1**: The hook SHALL run the existing lint direction first and independently of `.brain-79/drift.lock` presence and the C-5 env var: when any NUL-delimited entry of `git diff --cached --name-only -z --no-renames --diff-filter=ACMT` matches "^\.brain-79/(.*\.md|drift\.lock)$", run `brain79 --project-root . lint --strict` and end the hook with that command's non-zero exit status when it fails, before any new stale-set check runs.
- **C-2**: WHEN no path in the NUL-delimited output of `git diff --cached --name-only -z --no-renames` matches "^\.brain-79/.*\.md$", the hook SHALL compute the stale set as every (article, governed path) pair where the governed path appears in the article's `targets` map in `.brain-79/drift.lock` read from the Git index blob (no index entry means the lock is absent), the path appears as a NUL-delimited entry of `git diff --cached --name-only -z --no-renames --diff-filter=MDT`, and either the path is deleted from the index or its current digest differs from the digest recorded for that path in the article's `targets` entry.
  For a non-symlink path, the current digest is computed from the staged index blob only (working-tree state ignored); for a mode-120000 symlink index entry, the staged link target string is authoritative (the working-tree link at the governed path is ignored): relative targets resolve against the directory containing the symlink path, absolute targets are used as-is, working-tree symlinks along the resolved path are followed to the final real path, and the working-tree regular file at that final real path is hashed; the final real path must be contained in the resolved real project root. Both cases compute SHA-256 over the input selected by testing the first 8192 raw bytes (hash raw bytes when a NUL byte is present; otherwise strip one leading UTF-8 BOM and normalize CRLF to LF), formatted as `sha256:` plus the first 16 hex digits.
  The digest is uncomputable when the staged blob is unreadable or exceeds 10485760 bytes, the index mode is other than 100644, 100755, or 120000, or for a symlink when the working-tree resolved target is unreadable, exceeds 10485760 bytes, is missing, is non-regular, has a final real path escaping the resolved real project root, hits a symlink loop, or fails resolution; uncomputable digests count as differing and enter the stale set; intra-wiki markdown targets stay outside this comparison because any staged `.brain-79` markdown path disables the new check.
- **C-3**: The hook SHALL read the `enforcement` value from the working-tree `.brain-79/SCHEMA.md` using existing schema-loading semantics, defaulting to `strict` when loading raises or the value is missing or invalid, and, when the stale set is non-empty and the C-1 lint branch either was not triggered or exited 0, exit with status 1 in `strict` mode to block the commit and exit with status 0 in `balanced` or `advisory` mode so the commit proceeds, writing the C-4 message to stderr in both modes.
- **C-4**: The warn/block message SHALL contain, in order: first line `brain79 wiki sync check: <mode>` with `block` for strict and `warn` otherwise; one line `stale article: <article_path> triggered by: <governed_paths>` per stale article ordered by article_path in code point order, where article_path is the drift.lock `articles` key (no `.brain-79/` prefix) and triggering governed paths are sorted the same way, deduplicated, joined by `, `; five exact checklist lines `- Features added, modified, or removed?`, `- Architecture changes?`, `- ADR-worthy decisions?`, `- Product overview (product/overview) update?`, and `- Changelog entry?`; the bypass line `Skip only this check: BRAIN79_SKIP_WIKI_CHECK=1 git commit`; and strict mode adds `Bypass all hooks: git commit --no-verify`; the warn/block message SHALL NOT include the substring --no-verify in warn mode or any force commit flag, except for both prohibitions in article_path or governed path names on stale lines.
- **C-5**: The hook SHALL evaluate `BRAIN79_SKIP_WIKI_CHECK` only inside the stale-set branch after the C-1 lint branch finishes, skip the new stale-set check with no stale-check output when the variable equals `1`, and keep the C-1 lint branch and its exit status unchanged for every value; the hook SHALL NOT let any value of that variable skip or swallow a C-1 lint failure.
- **C-6**: The stale-set check SHALL cover only modifications, type changes, and deletions of governed paths listed in `.brain-79/drift.lock` article `targets` under the C-2 digest and deletion rule; the stale-set check SHALL NOT report a newly added path absent from those `targets`, so pure additions never trigger the check and rely on the checklist text only when another staged governed change triggers it, plus existing orient and CI backstops; any staged `.brain-79` markdown path disables the entire stale-set check, and deletion of `.brain-79` markdown files or `.brain-79/drift.lock` itself is an accepted coverage gap firing neither branch.
- **C-7**: The hook SHALL keep its new stale-set code path read-only; the hook SHALL NOT write or modify any file, refresh `.brain-79/drift.lock` digests, stage files, create commits, or regenerate or stage `.brain-79/INDEX.md` on that path.
- **C-8**: The new stale-set check SHALL emit no stdout or stderr and return exit status 0 (while any triggered C-1 lint branch keeps its own output and exit status) when the index `.brain-79/drift.lock` entry is absent and the working-tree lock is ignored, when the lock passes C-16 validation and no staged path matches a drift.lock `targets` key, or when the computed stale set is empty; when a `.git` directory exists and the pre-commit hook path does not exist by lstat no hook runs and no new-check output is produced, C-9 reports missing, and C-10 installs the v2 template on sync.
- **C-9**: WHEN the project root contains a `.git` directory, the `brain79 doctor` `git_hooks` check SHALL report exactly one status token `hook status: <status>` in its message: {`current`, `missing`, `outdated`, `locally-modified`, `third-party`}, classified from raw file bytes read without UTF-8 decoding and without newline normalization by precedence: `missing` when the pre-commit hook path does not exist by lstat; `locally-modified` when the path exists but is not a regular file by lstat or a regular file whose bytes cannot be read; `third-party` when readable raw bytes lack the ASCII substring `# brain-79 pre-commit hook`; `current` when readable bytes equal the v2 hook template; `outdated` when its SHA-256 of raw file bytes equals `098c5df2c1da2435d0b791a4e40477fbc493755dbf2d62edd1d2b952857f03c0`; `locally-modified` otherwise.
  The check status is `ok` only for an executable `current` or `third-party` hook (os.access X_OK semantics), `warning` with `chmod +x` in the check actionable text for any non-executable regular-file hook regardless of token, and `warning` for `missing`, `outdated`, or `locally-modified`.
- **C-10**: The hook sync path reached by `brain79 init` and `brain79 update-project` SHALL, when a `.git` directory exists at sync time (including one auto-initialized by init), install the v2 hook template with executable bit set only when the hook path does not exist by lstat, overwrite a regular file classified `outdated` with the v2 template and set its executable bits by OR-ing 0o111 with its existing mode bits, leave a regular `current` hook bytes and executable bit unchanged, preserve `locally-modified`, `third-party`, and existing non-regular hook paths (directories, symlinks including dangling symlinks) untouched without following symlinks, write nothing when dry run is requested, and leave hooks untouched when init is invoked with the no-git-hooks option including its --upgrade path while the update-project CLI always syncs hooks; when no `.git` directory exists at sync time the path writes nothing.
- **C-11**: Each of the three template sources `src/brain79/templates/AGENTS.md`, `src/brain79/templates/HARNESS_COMPACT.md`, and `src/brain79/templates/SKILL.md` and each of the five generated copies `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, and `.agents/plugins/brain79/skills/brain79-wiki/SKILL.md` SHALL contain the exact sentence `On-demand recording applies only to session summaries and session-closing records.` while `src/brain79/templates/AGENTS.md` stays at or under 6800 bytes by condensing existing template prose.
- **C-12**: Each surface named in C-11 SHALL contain the exact sentence `Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.`
- **C-13**: Dev-tier `tests/test_wiki_commit_sync_hook.py` SHALL cover the hook matrix across warn/block modes, `strict`/`balanced`/`advisory` enforcement, governed modification, deletion, type changes, non-ASCII path; wiki-staged/type-changed commits with non-ASCII wiki path, env bypass `1` with failing C-1 lint guard, dry-run no-write, init/init --upgrade no-git-hooks opt-outs, divergent worktree versus index lock, malformed schema and lock JSON missing version, articles, or entry fields, control-character lock keys, oversized/unreadable staged blobs and resolved targets, non-regular index modes, unreadable or dangling hooks, symlink loops, resolution failures, and symlinked paths with dangling, escaping, oversized, or divergent targets, plus no-wiki/no-hook projects, doctor statuses with exec-bit precedence, template sentences in three sources and five generated copies, and negative assertions for C-4 forbidden substrings, asserting C-4/C-9/C-11/C-12/C-14 substrings, not snapshots.
- **C-14**: The pre-commit hook template in `src/brain79/core/init_project.py` SHALL start with `#!/usr/bin/env bash` on line 1, the exact marker line `# brain-79 pre-commit hook v2` on line 2, preserve the existing `set -e` line and PATH augmentation line, contain the literal substring lint --strict, and contain the regex text "^\.brain-79/(.*\.md|drift\.lock)$".
- **C-15**: The hook output outside article_path or governed path names on stale article lines, the template sources `src/brain79/templates/AGENTS.md`, `src/brain79/templates/HARNESS_COMPACT.md`, `src/brain79/templates/SKILL.md`, and the five generated copies named in C-11 SHALL remain free of any force commit flag, defined as the literal substring `git commit --force`; non-commit CLI flags using --force, such as git push flags, remain allowed.
- **C-16**: WHEN the C-2 trigger holds, the C-1 lint branch either was not triggered or exited 0, and an index `.brain-79/drift.lock` entry exists, the new stale-set check SHALL consult `BRAIN79_SKIP_WIKI_CHECK` before reading the lock, skip the new check when it equals `1`, and otherwise fail closed before stale-set computation when the lock is unreadable, fails the existing drift.lock validation semantics in `src/brain79/core/drift.py` (parse_drift_lock_text and validate_drift_lock_data), or has ASCII control characters (U+0000-U+001F or U+007F) in an article or target key: write `brain79 wiki sync check: lock-error` without the C-4 message to stderr and exit with status 1 in `strict` mode or status 0 in `balanced` or `advisory` mode.

## Execution slices

| Stage | Scope | AC coverage | Depends on |
|---|---|---|---|
| S1 | Hook template v2, stale-set check, malformed-lock handling in `src/brain79/core/init_project.py` plus matrix tests in `tests/test_wiki_commit_sync_hook.py`, and re-anchor tests that intentionally commit governed drift with the env bypass including `tests/test_handoff_removal.py` | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-14, AC-16 | - |
| S2 | Doctor hook status detection in `src/brain79/core/doctor.py` and sync upgrade path plus init --upgrade opt-out forwarding in `src/brain79/core/init_project.py`, with tests in `tests/test_wiki_commit_sync_hook.py` | AC-9, AC-10 | S1 |
| S3 | Template policy sentences in the three template sources, regenerated five generated copies via `brain79 update-project`, governing articles `.brain-79/features/project-upgrade-and-multi-harness-doctor.md` and `.brain-79/features/session-triage-and-research-persistence.md` sync with drift.lock digest refresh, and tests in `tests/test_wiki_commit_sync_hook.py` and `tests/test_generator_process_rules.py` | AC-11, AC-12, AC-13, AC-15 | S1, S2 |

## Acceptance criteria (Given / When / Then)
### AC-1: existing wiki lint direction runs first
- **Verifies**: C-1
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_existing_lint_direction_runs_first
### AC-2: stale set covers staged governed modification, deletion, and unicode paths
- **Verifies**: C-2
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_stale_set_covers_modified_deleted_and_unicode_governed_paths
### AC-3: strict blocks and non-strict warns
- **Verifies**: C-3
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_strict_mode_blocks_and_non_strict_warns
### AC-4: message lists stale articles, checklist, and bypass lines
- **Verifies**: C-4
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_message_lists_stale_articles_checklist_and_bypass_lines
### AC-5: env bypass skips only the new check
- **Verifies**: C-5
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_env_bypass_skips_only_new_check
### AC-6: pure additions absent from drift.lock are not reported
- **Verifies**: C-6
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_pure_addition_absent_from_drift_lock_is_not_reported
### AC-7: hook check is read-only
- **Verifies**: C-7
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_hook_check_leaves_worktree_index_and_drift_lock_unchanged
- **Hostile**: immutable-mutation-attempt
### AC-8: no-op cases
- **Verifies**: C-8
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_noop_without_lock_targets_or_stale_set
### AC-9: doctor reports five hook status tokens
- **Verifies**: C-9
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_doctor_reports_hook_status_tokens
### AC-10: sync refreshes outdated and preserves local or third-party hooks
- **Verifies**: C-10
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_sync_upgrades_outdated_and_preserves_local_or_third_party_hooks
### AC-11: templates scope on-demand recording to summaries and session-closing records
- **Verifies**: C-11
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_templates_state_on_demand_applies_only_to_summaries_and_session_closing_records
### AC-12: templates state the Type C completion criterion
- **Verifies**: C-12
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_templates_state_type_c_completion_criterion
### AC-13: test module covers the matrix with stable substring assertions
- **Verifies**: C-13
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_hook_matrix_covers_required_cases
### AC-14: hook template preserves shebang, v2 marker, set -e, PATH, lint strict, and wiki regex literals
- **Verifies**: C-14
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_hook_template_shebang_v2_marker_and_literal_anchors
### AC-15: output and policy surfaces never document a force commit flag
- **Verifies**: C-15
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_output_and_templates_never_document_force_commit_flag
### AC-16: malformed or unreadable lock fails closed per enforcement profile
- **Verifies**: C-16
- **Method**: test
- **Test ref**: tests/test_wiki_commit_sync_hook.py::test_malformed_or_unreadable_lock_fails_closed_per_enforcement_profile
