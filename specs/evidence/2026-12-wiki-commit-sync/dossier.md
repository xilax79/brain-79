---
type: topic
summary: "evidence dossier for SPEC-202612-wiki-commit-sync: incident ledger, constants ledger, guarantee inventory, and adversarial review record"
status: active
last_updated: 2026-12-26
---

# Dossier — SPEC-202612-wiki-commit-sync

## Problem and context

Code-only commits bypass wiki maintenance. In the squad79 project, commit `5b0a331` (2026-12-25 15:29:22 -0300) changed 7 files with 0 `.brain-79` paths, and the wiki update `4e0f63b` (15:33:29 -0300, 4 minutes 7 seconds later) touched only `.brain-79/features/INDEX.md` and `.brain-79/features/spec79-skill.md` after the human explicitly asked. The installed hook is the v1 template (byte-identical SHA-256 `098c5df2c1da2435d0b791a4e40477fbc493755dbf2d62edd1d2b952857f03c0`), which runs `lint --strict` only when `.brain-79/(.*.md|drift.lock)` paths are staged and exits 0 immediately for code-only commits. Template policy in generated AGENTS.md and CLAUDE.md makes session summaries on-demand only, so agents did not sync governing articles at code-commit time. Drift detection itself works: live `brain79 lint --strict` in squad79 exits 1 with `[Status: CRITICAL] [Enforcement: strict]` and 23 organizational errors (21 `governed file modified` plus 2 `new file matched applies_to pattern`). INDEX regeneration is already timestamp-idempotent in current main (`f2e8bbd`, `91fcd13`).

This spec adds a bidirectional pre-commit hook v2, the warn/block message artifact, doctor hook status reporting, the upgrade path that preserves locally-modified and third-party hooks, template policy sentences that make Type C governing-article sync a completion criterion, and a dev-tier test matrix. It does not implement the hook in squad79; rollout happens after merge, outside this spec.

### Evidence ledger

| Claim | Verbatim quote | Path:line |
|---|---|---|
| v1 hook template header | `# brain-79 pre-commit hook: validate wiki changes via lint --strict` | `src/brain79/core/init_project.py:164` |
| v1 hook triggers only on staged wiki paths (raw source line doubles each backslash inside the template literal) | `STAGED=$(git diff --cached --name-only --diff-filter=ACM | grep -E "^\\.brain-79/(.*\\.md|drift\\.lock)$" || true)` | `src/brain79/core/init_project.py:171` |
| v1 hook exits 0 on code-only commits | `if [ -z "$STAGED" ]; then` and `exit 0` | `src/brain79/core/init_project.py:172-174` |
| v1 hook invokes lint strict | `brain79 --project-root . lint --strict` | `src/brain79/core/init_project.py:177` |
| sync overwrites any hook carrying the marker | `if "# brain-79 pre-commit hook" in content:` | `src/brain79/core/init_project.py:636` |
| sync writes template unconditionally over marker hook | `hook_path.write_text(PRE_COMMIT_HOOK_SCRIPT, encoding="utf-8", newline="\n")` | `src/brain79/core/init_project.py:640` |
| sync preserves third-party manager | `preserved third-party git hook manager; add 'brain79 --project-root . lint --strict' to your hook configuration` | `src/brain79/core/init_project.py:648` |
| doctor only checks marker and executable bit | `if "# brain-79 pre-commit hook" in content and is_executable:` | `src/brain79/core/doctor.py:759` |
| doctor current message | `"Executable .git/hooks/pre-commit hook installed."` | `src/brain79/core/doctor.py:764` |
| doctor missing message | `"Pre-commit hook is not installed."` | `src/brain79/core/doctor.py:752` |
| doctor third-party message | `"Third-party git hook manager detected; hook preserved."` | `src/brain79/core/doctor.py:781` |
| AGENTS template on-demand policy | `record a session summary **only when explicitly requested by the user**` | `src/brain79/templates/AGENTS.md:19` |
| AGENTS template Type C policy | `Update governing articles (`features/`, `architecture/`, `decisions/`, `changelog/`) via `brain79_session_commit(...)`` | `src/brain79/templates/AGENTS.md:43` |
| compact template on-demand policy | `- **On-demand session notes**: in interactive sessions, record a session summary only when explicitly asked (e.g. "save note", "wrap up"). In autonomous sub-agent sessions, write one on exit.` | `src/brain79/templates/HARNESS_COMPACT.md:13` |
| SKILL template close policy without on-demand scoping | `- **Green close**: the closing agent follows green-close or no close: `uv run brain79 lint --strict` and `uv run brain79 ci-check --enforcement strict` exit 0 in the same commit as the documentation change, with no documentation-only bypass.` | `src/brain79/templates/SKILL.md:86` |
| SKILL template date policy | `- **Date congruence**: the committing agent updates last_updated in the same commit as the prose change.` | `src/brain79/templates/SKILL.md:87` |
| AGENTS generator reads template | `template_raw = (pkg_templates / "AGENTS.md").read_text(encoding="utf-8")` | `src/brain79/core/init_project.py:202` |
| compact generator reads template | `raw = (pkg_templates / "HARNESS_COMPACT.md").read_text(encoding="utf-8")` | `src/brain79/core/harnesses/_delimited.py:22` |
| skill copy generator writes rendered template | `skill_file.write_text(skill_rendered, encoding="utf-8", newline="\n")` | `src/brain79/core/init_project.py:557` |
| CLAUDE.md sync target uses compact block | `block = render_compact_harness_block()` | `src/brain79/core/harnesses/claude_code.py:24` |
| cursor rules sync target uses compact block | `block = render_compact_harness_block()` | `src/brain79/core/harnesses/cursor_rules.py:31` |
| copilot instructions sync target uses compact block | `block = render_compact_harness_block()` | `src/brain79/core/harnesses/copilot.py:24` |
| generated root AGENTS.md carries on-demand line | `- **On-demand session notes**: in interactive sessions, record a session summary **only when explicitly requested by the user**` | `AGENTS.md:19` |
| generated CLAUDE.md carries on-demand line | `- **On-demand session notes**: in interactive sessions, record a session summary only when explicitly asked (e.g. "save note", "wrap up"). In autonomous sub-agent sessions, write one on exit.` | `CLAUDE.md:13` |
| generated cursor rules carry on-demand line | `- **On-demand session notes**: in interactive sessions, record a session summary only when explicitly asked (e.g. "save note", "wrap up"). In autonomous sub-agent sessions, write one on exit.` | `.cursor/rules/brain79.mdc:18` |
| generated copilot instructions carry on-demand line | `- **On-demand session notes**: in interactive sessions, record a session summary only when explicitly asked (e.g. "save note", "wrap up"). In autonomous sub-agent sessions, write one on exit.` | `.github/copilot-instructions.md:13` |
| enforcement field parsed from SCHEMA | `if "enforcement" in meta and meta.get("enforcement") is not None:` | `src/brain79/core/frontmatter.py:637` |
| default enforcement when missing | `enforcement: Literal["strict", "balanced", "advisory"] = "strict"` | `src/brain79/core/frontmatter.py:509` |
| invalid enforcement falls back to strict | `enforcement = "strict"` | `src/brain79/core/frontmatter.py:646` |
| lint escalates drift to error in strict enforcement | `if active_schema.enforcement == "strict":` | `src/brain79/core/lint.py:292` |
| drift.lock digest format | `return "sha256:" + hasher.hexdigest()[:16]` | `src/brain79/core/drift.py:648` |
| digest CRLF and BOM normalization | `b = b.replace(b"\r\n", b"\n")` and `if b.startswith(b"\xef\xbb\xbf"):` | `src/brain79/core/drift.py:644-646` |
| digest raw bytes when NUL in first 8KB | `if b"\x00" in content_bytes[:8192]:` | `src/brain79/core/drift.py:640` |
| INDEX regeneration ignores volatile stamp | `Content comparable ignoring the volatile ``last_updated`` stamp.` | `src/brain79/core/navigation.py:509` |
| INDEX regeneration avoids timestamp-only writes | `Regenerating navigation on a later day must not dirty the worktree with` | `src/brain79/core/navigation.py:526` |
| wiki INDEX exists and schema is strict | `enforcement: strict` | `.brain-79/SCHEMA.md:8` |
| lint acquires existing per-article lock files | `lock = filelock.FileLock(str(lock_path), timeout=0)` and `lock.acquire()` | `src/brain79/core/lint.py:156-157` |
| drift.lock strict validation contract | `def validate_drift_lock_data(data: Any) -> dict[str, Any]:` and `Strictly validate parsed .brain-79/drift.lock v2.0 structure.` | `src/brain79/core/drift.py:1053-1054` |
| drift.lock parse entry | `def parse_drift_lock_text(raw: str, *, allow_empty: bool = False) -> dict[str, Any]:` | `src/brain79/core/drift.py:1120` |
| drift digest size cap | `MAX_DRIFT_FILE_SIZE = 10 * 1024 * 1024  # 10 MB` | `src/brain79/core/drift.py:72` |
| root docs and templates must have zero retired-term occurrences | `return text.lower().count("handoff")` and `zero_files = [` listing `README.md`, `llms.txt`, `ARCHITECTURE.md`, `AGENTS.md`, `CLAUDE.md` | `tests/test_handoff_removal.py:1281-1295` |
| AGENTS template size cap | `assert size_bytes <= 6800, f"AGENTS.md size {size_bytes} exceeds 6800 byte limit"` and measured size 6795 bytes | `tests/test_init_project.py:341` |
| installed hook must keep lint strict literal | `assert "lint --strict" in content` | `tests/test_git_hook.py:26` |
| hook template must keep wiki regex literal | `assert r"^\.brain-79/(.*\.md|drift\.lock)$" in PRE_COMMIT_HOOK_SCRIPT` | `tests/test_phase17_merge_migrate_doctor.py:399` |
| CLI whitelist stays at 24 | `assert len(WHITELIST) == 24` | `tests/test_content_synchronization.py:74` |
| public function count stays at 126 | `assert total == 126, total` | `tests/test_generator_process_rules.py:316` |
| lifecycle hook test commits dirty governed code with strict hook installed | `_git_run(clean_project, "add", "-A")` then `_git_run(clean_project, "commit", "-m", "dirty probe committed")` | `tests/test_handoff_removal.py:1240-1241` |
| generated copies must equal rendered template blocks | `assert block == expected_block, f"managed block in {rel} differs from rendered template"` | `tests/test_generator_process_rules.py:178` |
| generated SKILL copy equals rendered template | `assert _read(".agents/plugins/brain79/skills/brain79-wiki/SKILL.md") == skill_expected` | `tests/test_generator_process_rules.py:182` |
| non-commit bootstrap force flag in template | `brain79 bootstrap [--scope <scope>] [--force]` | `src/brain79/templates/SKILL.md:32` |
| non-commit validation force flag in template | `brain79 write <path> --content-file /dev/stdin --force-validation-skip` | `src/brain79/templates/SKILL.md:114` |
| squad79 incident code-only commit stats | `7 files changed, 226 insertions(+), 6 deletions(-)` with 0 `.brain-79` paths | live command `git -C $HOME/Documents/GitHub/squad79 show --stat --oneline 5b0a331` |
| squad79 incident wiki follow-up stats | `.brain-79/features/INDEX.md` and `.brain-79/features/spec79-skill.md` only | live command `git -C $HOME/Documents/GitHub/squad79 show --name-only --format='' 4e0f63b` |
| squad79 incident timestamps | `5b0a331 2026-12-25 15:29:22 -0300` and `4e0f63b 2026-12-25 15:33:29 -0300` | live command `git -C $HOME/Documents/GitHub/squad79 log --format='%h %ci %s'` |
| squad79 installed hook is stock v1 | installed hook lines 2-15 match the v1 template and `shasum -a 256` returns `098c5df2c1da2435d0b791a4e40477fbc493755dbf2d62edd1d2b952857f03c0` | `$HOME/Documents/GitHub/squad79/.git/hooks/pre-commit:2-15` |
| squad79 lint strict fails on drift today | `[Status: CRITICAL] [timeout_reached: false] [Enforcement: strict]` and `### Errors (23)` with exit status 1 | live command `brain79 lint --strict` in squad79 on 2026-12-26 |
| squad79 lint error breakdown | 21 matches `governed file modified`, 2 matches `new file matched applies_to pattern` | live command grep over the same lint output |
| squad79 generated CLAUDE.md carries on-demand line | `- **On-demand session notes**: in interactive sessions, record a session summary only when explicitly asked (e.g. "save note", "wrap up"). In autonomous sub-agent sessions, write one on exit.` | `$HOME/Documents/GitHub/squad79/CLAUDE.md:13` |
| squad79 generated AGENTS.md carries on-demand line | `record a session summary **only when explicitly requested by the user**` | `$HOME/Documents/GitHub/squad79/AGENTS.md:19` |
| INDEX idempotence landed on main | `f2e8bbd fix(navigation): timestamp-idempotent INDEX regeneration` and `91fcd13 fix(navigation): frontmatter-scoped stamp signature, CRLF normalization, canonical decisions index` | live command `git log --oneline -5` on this branch |

### Policy text surface inventory

`grep -rln "On-demand session notes\|only when explicitly requested by the user" . --exclude-dir=.git --exclude-dir=.venv` returns `src/brain79/templates/AGENTS.md`, `src/brain79/templates/HARNESS_COMPACT.md`, `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/brain79.mdc`, `.github/copilot-instructions.md`, and the benchmark fixture `benchmarks/scale/anchor/repo/AGENTS.md` (not a generator surface).

- Sources: `src/brain79/templates/AGENTS.md` (line 19 on-demand, line 43 Type C), `src/brain79/templates/HARNESS_COMPACT.md` (line 13 on-demand, line 12 Amnesia Test), `src/brain79/templates/SKILL.md` (no on-demand sentence; lines 82-88 distillation rules and green close).
- Generated copies in this repository: `AGENTS.md:19`, `CLAUDE.md:13`, `.cursor/rules/brain79.mdc:18`, `.github/copilot-instructions.md:13`; the SKILL copy `.agents/plugins/brain79/skills/brain79-wiki/SKILL.md:86-87` matches its template and was located by direct inspection rather than by the on-demand grep pattern.
- Generation paths: `sync_agents_manifest` reads `templates/AGENTS.md`; `render_compact_harness_block` reads `templates/HARNESS_COMPACT.md` for `CLAUDE.md`, `.cursor/rules/brain79.mdc`, and `.github/copilot-instructions.md`; `sync_project_mcp_configs` writes the rendered `SKILL.md` copy.

### Constants ledger

Regenerated by grep over the contract file (`grep -c -F <constant> specs/2026-12-wiki-commit-sync.md`):

| Constant | Value | C-item | Grep hit in the spec file |
|---|---|---|---|
| skip env var | `BRAIN79_SKIP_WIKI_CHECK` | C-4, C-5, C-16 | 3 |
| v2 marker line | `# brain-79 pre-commit hook v2` | C-14 | 1 |
| v1 stock hook digest | `098c5df2c1da2435d0b791a4e40477fbc493755dbf2d62edd1d2b952857f03c0` | C-9 | 1 |
| wiki-staged trigger regex | `^\.brain-79/(.*\.md|drift\.lock)$` | C-1, C-14 | 2 |
| new-check trigger regex (no staged .brain-79 markdown) | `^\.brain-79/.*\.md$` | C-2 | 1 |
| message first-line template | `brain79 wiki sync check: <mode>` | C-4 | 1 |
| stale line template | `stale article: <article_path> triggered by: <governed_paths>` | C-4 | 1 |
| checklist line 1 | `- Features added, modified, or removed?` | C-4 | 1 |
| skip bypass line | `Skip only this check: BRAIN79_SKIP_WIKI_CHECK=1 git commit` | C-4 | 1 |
| strict no-verify line | `Bypass all hooks: git commit --no-verify` | C-4 | 1 |
| force commit flag ban and allowed non-commit --force | `--force` | Invariants bullet 6, C-15 | 2 |
| doctor status token | `hook status: <status>` | C-9 | 1 |
| on-demand policy sentence | `On-demand recording applies only to session summaries and session-closing records.` | C-11 | 1 |
| Type C completion sentence | `Updating governing articles in the same commit as the code that changes governed behavior is a completion criterion under Type C triage.` | C-12 | 1 |
| test module path | `tests/test_wiki_commit_sync_hook.py` | C-13 | 21 |
| v2 shebang line | `#!/usr/bin/env bash` | C-14 | 1 |
| malformed lock message line | `brain79 wiki sync check: lock-error` | C-16 | 1 |
| force commit flag literal | `git commit --force` | C-15 | 1 |
| uncomputable blob size cap | `10485760` | C-2 | 1 |

## Alternatives considered

- Hook version detection: a bare version marker line is insufficient to classify locally-modified hooks because an edited v1 hook keeps the v1 header. Chosen: exact-byte current match against the v2 template plus SHA-256 recognition of the frozen v1 stock hook (`098c5df...`); any other hook carrying `# brain-79 pre-commit hook` is `locally-modified`. A pure template-hash scheme was rejected because it cannot distinguish a stock outdated hook from a locally edited hook.
- Digest source for staged files: working-tree content is not what the commit records, and `git add` then editing a file creates a mismatch. Chosen: the Git index blob (`git diff --cached` path list, staged blob content via the index), matching pre-commit semantics.
- Enforcement profile discovery: re-implementing frontmatter parsing inside bash would drift from `load_active_schema`; chosen: hook reads the active schema using existing schema-loading semantics (default strict on missing or invalid value).
- Hook helper structure: an internal private helper versus an inline bash template is implementation latitude; the contract forbids public CLI/MCP additions and new public top-level drift.py functions because existing counts stay fixed, and constrains only observable exit status, message, and read-only behavior.
- Doctor status severity: locally-modified and outdated hooks are actionable drift risks for adopters; executable current and third-party hooks report `ok`, absent, outdated, and locally-modified hooks report `warning`, and any non-executable regular-file hook reports `warning` with a chmod +x hint while non-regular hook paths stay warning without that hint.

## Risks and rollback

- False positives: a commit that stages only code governed by an article emits the warn/block message; staging the updated article (or the lock with reviewed prose) silences it, and the env bypass exists for intentional skips.
- False negatives are bounded and declared: pure additions absent from drift.lock targets are not detected by the stale-set computation (C-6); orient and CI remain the backstops.
- `brain79 doctor` exit codes change for projects with outdated or locally-modified hooks because those statuses are warnings; expected for adopters and visible in doctor output.
- Hook execution relies on `git`, `bash`-compatible shell, and the installed `brain79` binary/PATH already used by v1; no new runtime dependency is introduced.
- Rollback: plain revert of the spec implementation commit; no on-disk format, schema, or drift.lock format changes.

## Amendments

- Baseline: chars=18778; lines=138
- Preflight measurement, recorded at the first freeze-bound draft: preflight applied; pass-1 outcome: saturated (NOT-READY full disclosure, 22 uncapped credits from 2 blockers and 7 majors).
- Baseline note: initial dispatch baseline was chars=11579; lines=126; after the two NOT-READY redrafts, the saturation-reset refresh, and the round-4 patch the pass-2 patch and the fresh-cycle patch and probe-driven clarifications the single Baseline line now records chars=18778; lines=138.
- NOT-READY redraft: C-1, C-2, C-3, C-4, C-5, C-6, C-7, C-8, C-9, C-10, C-11, C-12, C-13, C-14, C-15 (whole clause family redrafted before fresh pass 1).
- Pass-1 NOT-READY resolutions (2026-12-26): blocker SP-1 fixed C-14 to shebang line 1 plus marker line 2; blocker SP-2 fixed C-9 status token and executable-bit severity precedence from byte reads; major SP-3 scoped C-8 to the new stale-set check; major SP-4 pinned env-var evaluation inside the stale-set branch after C-1; major SP-5 pinned C-1 to the existing ACM path enumeration; major SP-6 pinned C-2 to NUL-delimited unquoted paths; major SP-7 added regenerated generated-copy deliverable, C-11/C-12 generated copies, and the existing generator test to verification_commands; major SP-8 moved the hook-absent condition out of C-8 into observable doctor/sync behavior; major SP-9 added C-15 and AC-15 for the force commit flag ban across message and policy surfaces; minor SP-10 excluded intra-wiki markdown targets from the C-2 digest rule; minor SP-11 pinned article_path base, component order, and strict-only wording in C-4; minor SP-12 aligned C-13 and AC-13 with negative substring, generated-copy, and dry-run coverage; minor SP-13 pinned byte reads and outdated executable bit; minor SP-14 quoted the raw source line 171 in the evidence ledger.
- Approval delegation: the human owner xilax79 delegated owner approval for this specification in the triggering instruction that launched this authoring task; approval is applied by close_spec.sh on this branch. Owner handle: xilax79.
- Live verification corrections against the task brief (2026-12-26): commit `5b0a331` shows 7 files changed with 0 `.brain-79` paths (brief said 6 files); squad79 `brain79 lint --strict` exits 1 with 23 ERROR lines, of which 21 are `governed file modified` and 2 are `new file matched applies_to pattern` (brief said 23 drift errors governed-modified); installed squad79 hook matches the v1 template at SHA-256 `098c5df...` exactly.
- Reviewer roster: owner steering update delivered during authoring sets pass 1 and pass 2 reviewers to pi/opencode-go/deepseek-v4.1-flash@high (same family as author; recorded per ledger row). The shadow probe model `opencode-go/subq-savant-1.4-free` is deprecated by the provider (HTTP 410 observed earlier); the probe uses `opencode-go/subq-savant-1.5` and this deviation is recorded.
- Shadow probe: applied; witnesses=11.
- NOT-READY redraft 2: C-1, C-2, C-3, C-4, C-9, C-10, C-11, C-12, C-13, C-14, C-15, C-16 (clause family redrafted before fresh pass 1).
- Pass-2 NOT-READY resolutions (2026-12-26): blocker SP-1 fixed C-3 to allow an untriggered C-1 lint branch; major SP-2 pinned the index blob as the drift.lock read source; major SP-3 pinned NUL-delimited unquoted enumeration for C-1 and C-2; major SP-4 added C-16 malformed-lock fail-closed behavior and C-13 malformed schema/lock tests; major SP-5 added governing article sync and drift.lock refresh to S3; major SP-6 enumerated strict, balanced, advisory and env-equals-1 with failing lint in C-13; minor SP-7 removed the duplicate generated-AGENTS phrase; minor SP-8 added the no-git-hooks opt-out to C-10; minor SP-9 preserved set -e and PATH augmentation in C-14; minor SP-10 aligned the C-7 guarantee-inventory scope to the whole hook; minor SP-11 cited frontmatter lines 509 and 646; minor SP-12 separated the on-demand grep list from the SKILL policy pointer.
- Shadow probe: applied; witnesses=13.
- Saturation reset protocol event (2026-12-26): row 3 spent 10/10 credits with 13 PATCH tokens on a CHANGES verdict; row 3 carries the saturation-reset token, the single Baseline line was refreshed to the patched contract counts, and a fresh pass 1 is dispatched before any pass 2.
- Round 3 CHANGES resolutions (2026-12-26): blocker SP-1 scoped C-7 and Invariants bullet 3 to the new stale-set code path and documented the unchanged C-1 lint lock-file behavior; major SP-2 pinned C-16 malformed lock to existing drift.lock validation semantics; major SP-3 pinned uncomputable current digests to stale membership for oversized, unreadable, non-regular, dangling, and escaping targets; major SP-4 scoped the no-git-hooks opt-out to init and stated update-project always syncs hooks; minor SP-5 added the .git directory precondition to C-8/C-10; minor SP-6 extended the forbidden-substring exception to article_path.
- Shadow probe: applied; witnesses=13.
- Round 4 CHANGES resolutions (2026-12-26): major SP-1 pinned init --no-git-hooks including the --upgrade path as hook-untouched while update-project CLI always syncs hooks; major SP-2 pinned symlink target source to the staged index blob with relative/absolute resolution, final real-path containment, and working-tree target content hashing; minor SP-3 included oversized resolved symlink targets in the uncomputable list; minor SP-4 replaced the banned shape-valid wording with a concrete lock JSON fixture predicate; minor SP-5 declared ASCII control characters in lock keys malformed under C-16; minor SP-6 declared drift.lock deletion an accepted coverage gap in Invariants and C-6.
- Shadow probe: applied; witnesses=12.
- Pass-2 CHANGES resolutions (2026-12-26): major SP-1 extended C-6 to type changes and non-markdown deletions; major SP-2 restored unreadable staged blob and resolved target, non-regular index mode, and symlink loop/resolution uncomputable conditions in C-2; major SP-3 pinned lstat-based non-regular hook classification as locally-modified in C-9 and untouched no-follow preservation in C-10; minor SP-4 restated the same digest normalization for symlink targets; minor SP-5 pinned absolute/relative target resolution with containment, real-path containment, and loop failure as uncomputable; minor SP-6 reworded Invariants bullet 4 for unquoted NUL enumeration and type-changed paths; minor SP-7 named required lock fields version, articles, and entry fields; minor SP-8 aligned Invariants bullet 6 with the stale path-name exception. C-13 and C-16 also cover the added fixtures and post-lint ordering.
- Shadow probe: applied; witnesses=10.
- Confirmatory pass-2 CHANGES event (2026-12-26): the confirmatory pass 2 returned CHANGES (row 6), so the cycle ends without freeze; cited lines were patched and a fresh cycle starts with a fresh pass 1 (row 7) within the 8-row aggregate cap.
- Confirmatory pass-2 resolutions (2026-12-26): major SP-1 removed the non-markdown qualifier from C-6 and scoped exclusions to staged `.brain-79` markdown paths; major SP-2 rewrote C-2 digest rules explicitly for both non-symlink staged blobs and resolved working-tree symlink targets with staged link-target source, symlink-parent base resolution, final real-path containment, size cap on staged blobs and resolved targets, and loop/resolution failure uncomputable outcomes; major SP-3 changed C-16 to the non-triggered-or-exited-0 C-1 lint condition; minor SP-4 aligned Invariants bullet 6 with article_path and governed path names; minor SP-5 reworded Invariants bullet 4 to matched NUL-delimited unquoted entries; minor SP-6 defined C-8 hook absence by lstat. C-4 force flag ban now names force commit flag instead of the bare substring, and C-9 pins raw byte reads without UTF-8 decoding.
- Shadow probe: applied; witnesses=13.
- Round 7 CHANGES resolutions (2026-12-26): major SP-1 unified the C-2 digest output format as sha256: plus first 16 hex digits for both binary and normalized inputs; major SP-2 added `.brain-79/features/session-triage-and-research-persistence.md` governing sync and drift.lock digest refresh to S3; minor SP-3 corrected the constants-ledger --force attribution to Invariants bullet 6 and C-15; minor SP-4 aligned the guarantee-inventory Scope exception with article_path and governed path names. Probe-driven clarifications pinned the staged link target as authoritative, absolute and relative symlink resolution with final real path containment only, per-case uncomputable conditions, index-lock absence with working-tree lock ignored, whole-check disable for staged `.brain-79` markdown paths, new-check-only empty output in C-8, and AC-1 wording and test label.
- Shadow probe: applied; witnesses=9.
- Pre-pass-2 probe-driven resolutions (2026-12-26): C-11 sentence avoids the retired feature term enforced by the zero-occurrence test (uses session-closing records instead of handoffs) and preserves the 6800-byte AGENTS template cap; C-14 preserves the lint --strict and wiki regex literals required by existing hook tests; Invariants out-of-scope fixes no new CLI/MCP surface or public drift.py function; S1 re-anchors existing tests that intentionally commit governed drift with the env bypass; verification_commands adds the existing handoff-removal and init-project tests; Alternatives wording aligned with C-9 and the no-public-helper constraint.
- Shadow probe: applied; witnesses=8.
- Pass-2 row 8 CHANGES resolutions (2026-12-26): major SP-1 updated AC-14 title and Test ref to cover the C-14 literal anchors, added C-14 to C-13 substring assertions, and added tests/test_phase17_merge_migrate_doctor.py to verification_commands; minor SP-2 corrected the constants-ledger regex row to C-1 and C-14 with count 2; minor SP-3 aligned the guarantee-inventory Mechanism with index-entry absence and ignored working-tree lock.
- Escalation: accept-debt=xilax79
- Pre-confirmatory probe-driven clarifications (2026-12-26): C-2 containment resolves the real project root; C-4 exception explicitly covers both prohibited substrings on stale path names; C-6 ties type-change coverage to the C-2 digest rule and declares deleted `.brain-79` markdown accepted gap; C-9 limits the chmod hint to non-executable regular-file hooks; C-11 states the AGENTS template cap is preserved by condensing prose.
- Shadow probe: applied; witnesses=7.

- 2026-12-26: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-26: Lifecycle transition to in_progress via close_spec.sh; Reason: sanctioned lifecycle transition when in_progress; Re-freeze: Yes - see frozen_sha256 -
## Adversarial review ledger

| Pass | Reviewer | Verdict | Blockers | Majors | Minors | Credits | Budget | Dispositions |
|---|---|---|---|---|---|---|---|---|
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | NOT-READY | 2 | 7 | 5 | 22 | 10 | PATCH(C-1);PATCH(C-2);PATCH(C-4);PATCH(C-5);PATCH(C-8);PATCH(C-9);PATCH(C-10);PATCH(C-11);PATCH(C-12);PATCH(C-13);PATCH(C-14);PATCH(C-15);PATCH(AC-1);PATCH(AC-2);PATCH(AC-4);PATCH(AC-5);PATCH(AC-8);PATCH(AC-9);PATCH(AC-11);PATCH(AC-12);PATCH(AC-13);PATCH(AC-14);PATCH(AC-15) |

- Minor SP-10 (deepseek pass 1): the C-2 digest rule named raw byte digests for intra-wiki markdown lock targets; C-2 now excludes intra-wiki markdown targets from the comparison.
- Minor SP-11 (deepseek pass 1): C-4 article path base, ordering collation, and strict-only line wording were ambiguous; pinned to drift.lock key, Unicode code point order, and strict-mode addition.
- Minor SP-12 (deepseek pass 1): C-13 substring list named C-3 and omitted negative checks and dry-run coverage; C-13 and AC-13 corrected to a test Method.
- Minor SP-13 (deepseek pass 1): byte-safe hook reads and outdated non-executable bit outcome were unpinned; C-9 classifies from file bytes and C-10 sets the executable bit on outdated rewrite.
- Minor SP-14 (deepseek pass 1): evidence ledger quote for line 171 used evaluated template text; the row now quotes the raw source line.
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | NOT-READY | 1 | 5 | 6 | 14 | 10 | PATCH(C-1);PATCH(C-2);PATCH(C-3);PATCH(C-4);PATCH(C-9);PATCH(C-10);PATCH(C-11);PATCH(C-12);PATCH(C-13);PATCH(C-14);PATCH(C-15);PATCH(C-16);PATCH(AC-1);PATCH(AC-2);PATCH(AC-3);PATCH(AC-9);PATCH(AC-10);PATCH(AC-13);PATCH(AC-14);PATCH(AC-15);PATCH(AC-16) |

- Minor SP-7 (deepseek pass 1 row 2): generated AGENTS phrase was undefined and duplicated C-11; removed from C-13.
- Minor SP-8 (deepseek pass 1 row 2): C-10 omitted the no-git-hooks opt-out; C-10 now names the disabled-install no-write case.
- Minor SP-9 (deepseek pass 1 row 2): C-14 omitted the existing set -e and PATH expectation; C-14 now preserves both lines.
- Minor SP-10 (deepseek pass 1 row 2): guarantee inventory scope was narrower than C-7; scope aligned to the whole hook.
- Minor SP-11 (deepseek pass 1 row 2): enforcement fallback citation missed line 509; both 509 and 646 are now separate ledger rows.
- Minor SP-12 (deepseek pass 1 row 2): policy inventory grep claim included SKILL lines 86-87; the grep list and the direct inspection pointer are now separated.
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 1 | 3 | 2 | 10 | 10 | PATCH(C-1);PATCH(C-2);PATCH(C-4);PATCH(C-7);PATCH(C-8);PATCH(C-9);PATCH(C-10);PATCH(C-13);PATCH(C-16);PATCH(AC-2);PATCH(AC-10);PATCH(AC-13);PATCH(AC-16);PATCH(INV);saturation-reset |

- Minor SP-5 (deepseek pass 1 row 3): C-8/C-10 absent-hook clauses omitted the .git directory precondition; both now condition on a .git directory or state no-repository behavior.
- Minor SP-6 (deepseek pass 1 row 3): C-4 forbidden-substring exception covered governed paths but not article_path; the exception now names article_path and governed path names on stale lines.
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 2 | 4 | 4 | 10 | PATCH(C-1);PATCH(C-2);PATCH(C-4);PATCH(C-6);PATCH(C-9);PATCH(C-10);PATCH(C-13);PATCH(C-15);PATCH(C-16);PATCH(AC-2);PATCH(AC-10);PATCH(AC-13);PATCH(INV) |

- Minor SP-3 (deepseek pass 1 row 4): uncomputable list named staged blob size but not symlink target size; C-2 now names over-10485760-byte resolved symlink targets.
- Minor SP-4 (deepseek pass 1 row 4): C-13 used the banned word valid in a fixture predicate; replaced with a lock JSON missing version or entry fields.
- Minor SP-5 (deepseek pass 1 row 4): newline and control characters in lock keys could split stale lines; C-16 now treats ASCII control characters in keys as malformed lock-error.
- Minor SP-6 (deepseek pass 1 row 4): drift.lock deletion triggered neither branch without declaration; Invariants and C-6 now declare it an accepted coverage gap.
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 3 | 5 | 6 | 6 | PATCH(C-2);PATCH(C-6);PATCH(C-9);PATCH(C-10);PATCH(C-13);PATCH(C-16);PATCH(INV) |

- Minor SP-4 (deepseek pass 2 row 5): symlink digest clause did not restate normalization; C-2 now binds the same digest algorithm and normalization for symlink targets.
- Minor SP-5 (deepseek pass 2 row 5): further working-tree symlinks and loops were unpinned; C-2 resolves real paths with containment checks and treats loops or resolution failures as uncomputable.
- Minor SP-6 (deepseek pass 2 row 5): Invariants bullet 4 claimed unchanged lint behavior while C-1 adds type-change enumeration; reworded to keep its role with unquoted NUL ACMT enumeration.
- Minor SP-7 (deepseek pass 2 row 5): C-13 fixture named a nonexistent entries lock field; now names v1 lock fields version, articles, and entry fields.
- Minor SP-8 (deepseek pass 2 row 5): Invariants bullet 6 lacked the stale path-name exception present in C-15; aligned.
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 3 | 3 | 6 | 6 | PATCH(C-2);PATCH(C-4);PATCH(C-6);PATCH(C-8);PATCH(C-9);PATCH(C-10);PATCH(C-13);PATCH(C-16);PATCH(INV) |

- Minor SP-4 (deepseek pass 2 row 6): Invariants bullet 6 said stale article path names while C-4/C-15 except article_path and governed path names; aligned.
- Minor SP-5 (deepseek pass 2 row 6): Invariants bullet 4 wording strained around unquoted enumeration and lint arguments; restated as matched NUL-delimited unquoted entries that trigger lint first.
- Minor SP-6 (deepseek pass 2 row 6): C-8 hook absence phrasing conflicted with lstat-based classification; pinned lstat absence.
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 2 | 2 | 4 | 10 | PATCH(C-2);PATCH(C-6);PATCH(C-8);PATCH(AC-1) |

- Minor SP-3 (deepseek pass 1 row 7): constants ledger attributed bare --force to C-4; corrected to Invariants bullet 6 and C-15.
- Minor SP-4 (deepseek pass 1 row 7): guarantee-inventory Scope omitted the path-name exception; updated to outside article_path or governed path names on stale article lines.
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 1 | 2 | 2 | 6 | PATCH(AC-14);PATCH(C-13) |

- Minor SP-2 (deepseek pass 2 row 8): constants-ledger wiki regex row named only C-1 and count 1; updated to C-1, C-14 and count 2.
- Minor SP-3 (deepseek pass 2 row 8): guarantee-inventory row 5 Mechanism said lock absent; reworded to index-entry absence with ignored working-tree lock.
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 1 | 0 | 6 | none |

- Minor SP-1 (deepseek confirmatory pass 2 row 9): dossier Alternatives wording claimed any non-executable existing hook gets a chmod hint; aligned with C-9 regular-file scope.

## Guarantee inventory

| Guarantee | Owning C | Mechanism | Scope | Hostile window |
|---|---|---|---|---|
| Hook new stale-set code path never writes or modifies files, never refreshes drift.lock digests, never stages or creates commits, and never regenerates or stages INDEX; the unchanged C-1 lint command keeps its existing lock-file behavior (Invariants bullet 3) | C-7 | the new stale-set code path performs read-only git inspection and writes only to stderr; the template uses no write, git add, commit, or digest-refresh commands; the unchanged C-1 lint command keeps its existing .locks filelock behavior outside this claim | new stale-set check and message path only; the C-1 lint invocation is excluded | if a regression adds a write on the new path, the before/after worktree, index, and drift.lock snapshot assertion in AC-7 fails; runtime does not sandbox shell writes; existing C-1 lint lock-file touches are denied by no claim |
| Existing lint direction keeps its role and env bypass does not affect it (Invariants bullet 4) | C-1, C-5 | C-1 enumerates unquoted NUL-delimited ACMT wiki markdown or drift.lock paths and runs lint --strict first and independently of the new check and env var; the env var is evaluated only inside the stale-set branch after C-1 finishes | added, copied, modified, or type-changed `.brain-79` markdown or drift.lock paths and the new stale-set branch | if branch ordering regresses, AC-1 with the env var set and staged failing wiki markdown still observes lint failure blocking the commit and swallow-free exit status |
| Locally-modified or third-party hook is never overwritten (Invariants bullet 5) | C-10 | sync classifies hook content from bytes before writing and writes only an absent or outdated stock hook, setting executable bit for outdated rewrites | init and update-project hook sync | if classification regresses, AC-10 byte comparison on locally-modified and third-party fixtures fails; sync only writes exact absent or outdated content |
| Force commit flag is never documented in hook output or policy templates (Invariants bullet 6) | C-15 | C-4 message template hardcodes bypass lines without a force flag; C-15 bans the literal git commit --force substring on hook output outside article_path or governed path names on stale article lines, the three template sources, and the five generated copies while allowing non-commit CLI --force flags | warn/block message outside article_path or governed path names on stale article lines, three template sources, five generated copies | if templating introduces a force commit flag, AC-4 negative substring assertions and AC-15 source/copy scan fail |
| Projects without `.brain-79/drift.lock` are unaffected by the new stale-set check (Invariants bullet 7) | C-8 | the new stale-set check emits no stdout or stderr and returns 0 when the index drift.lock entry is absent with the working-tree lock ignored; the C-1 lint branch keeps its own output and exit status | new stale-set check only | if the guard regresses, AC-8 absent-index-lock fixture observes output or non-zero exit; the C-1 lint branch is covered separately by AC-1 |

## Closure checklist

- [ ] Closure motive: recorded at closure
- [ ] Evidence pruned at closure: none recorded yet
- [ ] Evidence remainder archived to specs/archive/2026-12-wiki-commit-sync/evidence/
- [ ] Dossier pointer resolves after archive move

[← Back to Index](../INDEX.md)
