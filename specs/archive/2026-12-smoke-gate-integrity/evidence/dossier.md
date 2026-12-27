# Dossier — SPEC-202612-smoke-gate-integrity

## Problem and context

Mainline `smoke.sh` exits 1 on a clean tree at HEAD 2921550: the measured run reports `pass=128 fail=8` with seven permanent-red checks from two families plus one owner-blocked PyPI precondition check. Family A checks assert diff confinement or emptiness over a moving base..HEAD or base..working-tree range (E1 AC-9 and E6 AC-4/AC-5/AC-7/AC-8); Family B fixtures commit deliberate drift after `brain79 init` installed the v2 pre-commit hook, so the hook blocks the fixture baseline commit and the two Phase 22 checks fail. The delivery removes eight history-dependent checks from mainline smoke (five moving-range base..HEAD or base..worktree checks plus three fixed-commit checks whose SHAs exist only on unmerged local feature refs and are not ancestors of origin/main), hardens every smoke fixture commit with `--no-verify`, owner-gates the PyPI AC-7 remote check through a tested helper script, makes smoke portable for a full-history CI job through tested helper scripts, and adds a mechanical pytest scanner plus a CI smoke job so neither family can return. This bugfix does not complete E1 or E6, does not change hook v2 or ci-check product behavior, and touches no PyPI publishing action. Preflight also measured the full suite at HEAD 2921550: two stale-baseline tests (`tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed`, pinning a literal 0.24.0 feature version, and `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded`, pinning a whole-file `pyproject.toml` SHA-256) already fail on a clean tree; because the hard requirement is a green full suite via `bash scripts/gate-test.sh`, the spec repairs exactly those two stale-baseline assertions in C-21 and C-22 and declares no other pre-existing failure in scope.

## Alternatives considered

- Remove only the two broken Family B fixtures and keep Family A base..HEAD checks: rejected because every later commit on mainline makes a base..HEAD confinement check red again.
- Keep the fixed..fixed E1/E2 checks: rejected after preflight verification because their endpoint commits are reachable only from local unmerged feature refs and tags, not from origin/main; a fresh full-history clone of the delivery branch fails their rev-parse guards.
- Convert E6 token checks to HEAD-intrinsic assertions: rejected for this bugfix because `tests/test_generator_process_rules.py` already owns the template token coverage and the E6 spec's own squad gate owns its candidate confinement proof.
- Run `bash smoke.sh` inside pytest: rejected because it would multiply the measured 79.86 s smoke run across all five CI matrix cells; one existing-workflow `smoke` job plus fast static governance tests covers both the whole-suite regression and the pattern-regression cases.
- Configure smoke fixtures with `BRAIN79_SKIP_WIKI_CHECK=1`: rejected because explicit `--no-verify` on fixture baseline commits is single-point, does not depend on hook internals, and matches the four fixtures that already use it.

## Risks and rollback

- Risk: the CI `smoke` job needs network access for the pinned gitleaks tarball, uv build isolation, and the isolated tool install; rollback is a plain revert of the delivery commits that edit `smoke.sh`, `.github/workflows/ci.yml`, `tests/test_smoke_gate_integrity.py`, `tests/test_generator_process_rules.py`, `tests/test_phase22_fts5_index.py`, and the four helper scripts under `scripts/`.
- Risk: a future smoke fixture commit omits `--no-verify`; `test_smoke_commit_commands_use_no_verify` fails in every pytest run and the CI smoke job also fails if the hook blocks the fixture.
- Risk: removing the five Family A checks loses mainline visibility of E1/E6 candidate confinement; both specs remain `in_progress` and their own squad runs retain those stage gates.
- Risk: the validator-absent branch of e2 AC-12 reduces coverage on a machine without the spec79 skill; the owner machine keeps full validator execution and the pytest suite still runs repository governance tests.

## Guarantee inventory

| Guarantee | Owning C | Mechanism | Scope | Hostile window |
|---|---|---|---|---|
| Violations of C-1, or C-4 that the C-12 and C-13 scanners detect fail the pytest gate, and any smoke.sh run that reports a failure fails the CI smoke job | C-1 | scanner tests in every pytest job plus full-history CI smoke job | `smoke.sh` at commit time and clean-HEAD run time | a scanner bug can miss a violation and let it merge; the guarantee covers only scanner-detected violations |
| Violations of C-4 that the C-13 scanner detects fail the pytest gate and a hook-blocked fixture commit makes smoke and CI fail | C-4 | `tests/test_smoke_gate_integrity.py::test_smoke_commit_commands_use_no_verify` scanner in every pytest job, hook v2 blocking the fixture commit, and the full-history CI smoke job | text scanned in `smoke.sh` and fixture runtime commits in CI | a scanner bug can miss a commit lacking --no-verify and hook policy or CI must catch it, else a missed textual violation can merge |
| Whole-smoke regressions fail CI | C-16 | `.github/workflows/ci.yml` `smoke` job runs `bash smoke.sh` on full history | every push and pull request to main | a missing or shallow job is caught by `test_ci_workflow_has_full_history_smoke_job` |

## Preflight evidence ledger

Authoring date: 2026-12-26. Baseline HEAD: `2921550` on branch `squad/pypi--distribution-0dbe8809`. Claims below were verified in the repository at that HEAD; commit facts were verified with `git log`.

| Claim | Verbatim quote | Path:line |
|---|---|---|
| Family A E1 AC-9 check is tagged and diffs hardcoded base against HEAD | `# [NEW S2@e1-spec-contract AC-9] frozen and legacy specification surfaces stay byte-identical` / `s2_ac9_base="26798d297b95bc2fd8684fde879405cf36a067a6"` / `git -C "$REPO_ROOT" diff --name-only "$s2_ac9_base" HEAD -- specs/TEMPLATE.md` | `smoke.sh:2257`, `smoke.sh:2259`, `smoke.sh:2261` |
| Family A E6 AC-4 base is the E6 stage base and diffs against working tree | `# [NEW S2@e6-generator-process-rules AC-4] templates and generated copies carry all seven distillation rule tokens as literal substrings within a confined non-empty candidate diff` / `e6s2_ac4_base="7ed9ec2dc5b16257c955fac804337e18401e0c66"` / `e6s2_ac4_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s2_ac4_base" 2>/dev/null)"` | `smoke.sh:2582`, `smoke.sh:2585`, `smoke.sh:2586` |
| Family A E6 AC-5 and AC-7 and AC-8 use the same moving base | `e6s2_ac5_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s2_ac5_base" 2>/dev/null)"` / `e6s3_ac7_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s3_ac7_base" 2>/dev/null)"` / `e6s3_ac8_changed="$(git -C "$REPO_ROOT" diff --name-only "$e6s3_ac8_base" 2>/dev/null)"` | `smoke.sh:2603`, `smoke.sh:2620`, `smoke.sh:2636` |
| E1 fixed..fixed check uses two immutable SHAs | `s1_ac10_base="8a52d494059c603ecac4e3c2392b494909cebcaf"` / `s1_ac10_candidate="9728aef3d2149ff6c56cf8b09350e051fe0a6da5"` | `smoke.sh:2206`, `smoke.sh:2207` |
| E2 fixed..fixed checks use the same immutable pair plus one more fixed pair | `e2s3_ac10_base="8a52d494059c603ecac4e3c2392b494909cebcaf"` / `git -C "$REPO_ROOT" diff --name-only 8c700afcce240ba613eb79d02b99f7c5b15b1255 9728aef3d2149ff6c56cf8b09350e051fe0a6da5` | `smoke.sh:2357`, `smoke.sh:2375` |
| e2 AC-12 depends on the local spec79 skill path | `bash "${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh" specs/2026-12-scar-eradication-roadmap-compaction.md --specs-root specs` | `smoke.sh:2388` |
| Two repository doctor checks filter only the git_hooks category | `grep -E '^\[(!|✗)\]' \| grep -v 'git_hooks' \|\| true` | `smoke.sh:804`, `smoke.sh:2145` |
| CI doctor allowlist includes git_merge_driver in addition to git_hooks | `DOCTOR_WARNING_ALLOWLIST: set[str] = {` / `"handoff_hygiene",` / `"git_hooks",` / `"git_merge_driver",` | `tests/test_ci_workflow.py:26-29` |
| PyPI AC-7 smoke check is unconditional and hits the remote | `# [NEW S3@pypi--distribution-0dbe8809 AC-7] no stale remote feat/* heads remain (owner action)` / `git ls-remote --heads origin 'feat/*'` | `smoke.sh:3059`, `smoke.sh:3061` |
| PyPI AC-7 spec text is an owner publish-day inspection | `the command prints no rows, the checklist records the observed visibility state` | `specs/2026-12-phase-20-pypi-distribution.md:288` |
| Family B fixture commits baseline drift without --no-verify | `git -C "$S2P22_AC3_DIR" commit -q -m "baseline with unrelated other drift"` / `git -C "$S2P22_AC4_DIR" commit -q -m "baseline with other drift"` | `smoke.sh:1035`, `smoke.sh:1064` |
| Family B checks are the two REG ci-check checks | `# [REG] diff-scoped ci-check ignores unrelated pre-existing drift` / `# [REG] clean tree without diff falls back to full-corpus drift (parity-class)` | `smoke.sh:963`, `smoke.sh:1051` |
| Three latent fixture commits also lack --no-verify | `git -C "$dir" commit -q -m "s3 fixture"` / `git -C "$dir" commit -q -m "s4 fixture"` / `git -C "$S4P22_AC15_DIR" commit -q -m "s4 ac15 fixture"` | `smoke.sh:1157`, `smoke.sh:1397`, `smoke.sh:1493` |
| Four hook-lock fixtures already use --no-verify | `git -C "$S1_HOOK_DIR" commit -q --no-verify -m "s1 fixture"` / `git -C "$S3_HOOK_DIR" commit -q --no-verify -m "s3 hook fixture"` | `smoke.sh:2674`, `smoke.sh:2737`, `smoke.sh:2740`, `smoke.sh:2875` |
| init --no-git disables only automatic git init, not hook installation | `"--no-git",` / `dest="auto_git_init",` / `help="Skip automatic git repository initialization in software profile"` | `src/brain79/cli/dispatch.py:95-99` |
| init always calls sync_git_hooks after creating the wiki | `sync_git_hooks(project_root, install=install_git_hooks_flag)` | `src/brain79/core/init_project.py:1529` |
| Hook v2 marker exists in the product template | `# brain-79 pre-commit hook v2` / `_PRE_COMMIT_HOOK_MARKER = b"# brain-79 pre-commit hook"` | `src/brain79/core/init_project.py:167`, `src/brain79/core/init_project.py:647` |
| Auto git init is gated by the separate flag | `if profile_clean == "software" and auto_git_init:` | `src/brain79/core/init_project.py:1447` |
| E1 spec is still in progress | `status: in_progress` | `specs/2026-12-spec-contract-reconciliation.md:6` |
| E6 spec is still in progress and owns the four base-relative smoke checks | `status: in_progress` / `THE smoke deliverable SHALL add feature-namespaced checks ... that PASS on the candidate and FAIL on the stage base tree \`7ed9ec2dc5b16257c955fac804337e18401e0c66\`` | `specs/2026-12-generator-process-rules.md:6`, `specs/2026-12-generator-process-rules.md:75` |
| E1 AC-9 spec criterion is inspection of byte-identical surfaces | `### AC-9: frozen and legacy specification surfaces stay byte-identical` | `specs/2026-12-spec-contract-reconciliation.md:145` |
| PyPI spec is approved and is the declared dependency | `spec_id: SPEC-202612-phase-20-pypi-distribution` / `status: approved` | `specs/2026-12-phase-20-pypi-distribution.md:3`, `specs/2026-12-phase-20-pypi-distribution.md:6` |
| CI workflow has no smoke invocation | `grep -c smoke .github/workflows/ci.yml` returned `0` | `.github/workflows/ci.yml:1-119` |
| CI test job has a 20-minute timeout and pytest step | `timeout-minutes: 20` / `run: uv run pytest -q --basetemp="${RUNNER_TEMP:-/tmp}/.pytest_tmp"` | `.github/workflows/ci.yml:16`, `.github/workflows/ci.yml:50` |
| Commit 37af181 introduced the E1-E7 wiki quality plan | `37af18194b34a43d185f1cbe76164b1da18da4e4 2026-12-24 feat: wiki quality plan 2026-12 (E1-E7, test tiering, UAT harness)` | `git history 37af181` |
| Commit 78fb1bd introduced the Phase 22 checks | `78fb1bd73efb7a2774e581b91882cca1d40ccb4b 2026-12-17 feat(v0.22.0): hot-path performance engine (SPEC-202612-phase-22)` | `git history 78fb1bd` |
| Commit d16b719 shipped the v2 hook | `d16b719f41f2040f3711ed4ea4ac3a711fd8d3ec 2026-12-26 feat(v0.24.0): commit-time wiki sync hook with bidirectional drift checks` | `git history d16b719` |
| E1 AC-9 diff at HEAD is non-empty for TEMPLATE and the PyPI spec | `git diff --name-only 26798d297b95bc2fd8684fde879405cf36a067a6 HEAD -- ...` returned `specs/2026-12-phase-20-pypi-distribution.md` and `specs/TEMPLATE.md` | `smoke.sh:2261` |
| The three fixed-commit smoke pairs are not reachable from origin/main | `git merge-base --is-ancestor 8a52d494059c603ecac4e3c2392b494909cebcaf origin/main` exited 1; same for 9728aef and 8c700af; `git ls-remote --tags origin` returned 0 rows | `git remote origin` |
| PyPI AC-5 add-commit is on origin/main history | `78fb1bd73efb7a2774e581b91882cca1d40ccb4b` is the archived spec add-commit and `git merge-base --is-ancestor 78fb1bd origin/main` exited 0 | `git history 78fb1bd` |
| CI test matrix checkouts are shallow by default | `uses: actions/checkout@v7` with no `fetch-depth` input in both `test` and `test-polyglot` jobs | `.github/workflows/ci.yml:39`, `.github/workflows/ci.yml:93` |
| Gitleaks release checksums for four assets | release checksums file lists `b40ab0ae...` darwin_arm64, `dfe101a4...` darwin_x64, `e4a487ee...` linux_arm64, `551f6fc8...` linux_x64 | `gitleaks_8.30.1_checksums.txt` (release asset) |
| Current AC-6 pins only the Darwin arm64 hash | `pypi_s3_ac6_expected="b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5"` | `smoke.sh:3035` |
| The PyPI AC-7 remote has 9 `feat/*` heads at HEAD | `git ls-remote --heads origin 'feat/*'` returned 9 rows | `git remote origin` |
| Smoke has 136 checks: 73 NEW and 63 REG | `record_pass "NEW` count 73; `record_pass "REG"` count 63 | `smoke.sh` (grep counts) |
| Stale version literal causes one full-suite failure | `assert str(meta.get("version")) == "0.24.0", f"{rel} version changed"` | `tests/test_generator_process_rules.py:230` |
| Stale pyproject hash causes one full-suite failure | `assert hashlib.sha256(pyproject.read_bytes()).hexdigest() == pyproject_before` | `tests/test_phase22_fts5_index.py:613` |
| Current pyproject differs from that frozen hash | `sha256(pyproject.toml)` measured `0b2f22e0db552e9091116a3b30693c87207be39c84db9cdb43c4a8834cb86409` while the test expects `73170e9f...01172` | `tests/test_phase22_fts5_index.py:531` |
| First three synthesis articles carry 0.25.0 | `version: 0.25.0` for all three listed articles | `.brain-79/features/project-upgrade-and-multi-harness-doctor.md:5`, `.brain-79/features/session-triage-and-research-persistence.md:5`, `.brain-79/features/organizational-enforcement.md:5` |
| Full suite gate script runs pytest and totals check | `uv run pytest -q "$@"` / `bash scripts/check_test_totals.sh "$capture_file"` | `scripts/gate-test.sh:13`, `scripts/gate-test.sh:15` |
| Go / no-go: no existing spec file named for this slug | `ls specs/2026-12-smoke-gate-integrity.md` absent before authoring | `specs/` |

### Measured smoke run at HEAD 2921550

Command: `time bash smoke.sh` on a clean tree, 2026-12-26. Output tail: `pass=128 fail=8`; timing: `real 79.86`, `user 47.80`, `sys 19.84`; exit code `1`. The eight failing checks:

- `[REG] diff touching only src/auth.py scopes drift to auth article and ignores unrelated features/b.md drift` (smoke.sh:1048)
- `[REG] clean tree with no diff falls back to full-corpus drift and reports features/b.md` (smoke.sh:1076)
- `[NEW S2@e1-spec-contract AC-9]` (smoke.sh:2264)
- `[NEW S2@e6-generator-process-rules AC-4]` (smoke.sh:2597)
- `[NEW S2@e6-generator-process-rules AC-5]` (smoke.sh:2614)
- `[NEW S3@e6-generator-process-rules AC-7]` (smoke.sh:2630)
- `[NEW S3@e6-generator-process-rules AC-8]` (smoke.sh:2641)
- `[NEW S3@pypi--distribution-0dbe8809 AC-7]` (smoke.sh:3066)

### Measured full-suite baseline at HEAD 2921550

Command: `bash scripts/gate-test.sh` on 2026-12-26 (first run made while the dossier was still being written). Output tail: `3 failed, 1198 passed, 4 skipped, 2 warnings in 305.48s` and `total=1205 passed=1198 failed=3 skipped=4 xfailed=0 xpassed=0 errors=0`; timing `real 306.03`; exit code `1`. One failure (`tests/test_specs_governance.py::test_repository_specs_comply_with_adr_019`) was transient because the dossier file was created while the run was in flight; a targeted rerun after the dossier existed passed. The remaining two failures (`tests/test_generator_process_rules.py::test_wiki_synthesis_scar_free_and_templates_governed` and `tests/test_phase22_fts5_index.py::test_fts5_stdlib_only_and_inactive_excluded`) reproduce on a clean tree in targeted reruns and are the C-21/C-22 stale-baseline repairs. Cost: about 306 s for the full suite on the authoring host.

### Check inventory and fixture audit

History-range and remote checks (rule: fixed..fixed means two literal 40-hex commit SHAs; moving means any endpoint of `HEAD`, working tree, index, or a range token):

| Check | Lines | Kind | Disposition |
|---|---|---|---|
| `[NEW S1@e1-spec-contract AC-10]` | 2204-2212 | fixed..fixed (8a52d49..9728aef), endpoints unmerged and not on origin/main | remove (C-3) |
| `[NEW S2@e1-spec-contract AC-9]` | 2257-2265 | base..HEAD (26798d2..HEAD) | remove (C-3) |
| `[NEW S3@e2--scars--roadmap AC-10]` | 2355-2364 | fixed..fixed (8a52d49..9728aef), endpoints unmerged and not on origin/main | remove (C-3) |
| `[NEW S3@e2--scars--roadmap AC-11]` | 2367-2380 | fixed..fixed (8a52d49..9728aef and 8c700af..9728aef), endpoints unmerged and not on origin/main | remove (C-3) |
| `[NEW S2@e6-generator-process-rules AC-4]` | 2582-2598 | base..working tree (7ed9ec2) | remove (C-3) |
| `[NEW S2@e6-generator-process-rules AC-5]` | 2600-2615 | base..working tree (7ed9ec2) | remove (C-3) |
| `[NEW S3@e6-generator-process-rules AC-7]` | 2617-2631 | base..working tree (7ed9ec2) | remove (C-3) |
| `[NEW S3@e6-generator-process-rules AC-8]` | 2633-2642 | base..working tree (7ed9ec2) | remove (C-3) |
| `[NEW S3@pypi--distribution-0dbe8809 AC-5]` | 3005-3020 | add-commit ancestry vs HEAD; add-commit 78fb1bd is ancestor of origin/main | keep (C-2), full-history checkout in CI |
| `[NEW S3@pypi--distribution-0dbe8809 AC-7]` | 3059-3067 | remote owner check | owner-gate through scripts/smoke_pypi_ac7_gate.sh (C-6, C-7) |

Fixture-commit sites after `brain79 init` and their dependent checks:

| Fixture commit site | Line | `--no-verify` at HEAD | Dependent checks | Disposition |
|---|---|---|---|---|
| `S2P22_AC3_DIR` | 1035 | absent | 1: diff-scoped ci-check (963) | convert: add `--no-verify` (C-4, fixes broken `[REG]` check) |
| `S2P22_AC4_DIR` | 1064 | absent | 1: clean-tree full-corpus fallback (1051) | convert: add `--no-verify` (C-4, fixes broken `[REG]` check) |
| `s3p22_setup` fixture | 1157 | absent | 8: AC-6 (1177), AC-7 (1197), AC-8 (1228), AC-9 (1251), AC-10 (1271), AC-11 (1294), AC-12 (1317), S5 AC-19 (1587) | convert: add `--no-verify` (C-4, latent class) |
| `s4p22_setup` fixture | 1397 | absent | 3: AC-13 (1417), AC-14 (1432), AC-15 (1460) | convert: add `--no-verify` (C-4, latent class) |
| `S4P22_AC15_DIR` second commit | 1493 | absent | 1: AC-15 (1460) | convert: add `--no-verify` (C-4, latent class) |
| `S1_HOOK_DIR` fixture | 2674 | present | 3: AC-14 (2644), AC-3 (2686), AC-5 (2715) | keep (already `--no-verify`) |
| `S1_LOCK_DIR` fixture commits | 2737, 2740 | present | 1: AC-16 (2726) | keep (already `--no-verify`) |
| `S3_HOOK_DIR` fixture | 2875 | present | 1: AC-13 wiki (2860) | keep (already `--no-verify`) |

Counts: 9 fixture commit invocations in `smoke.sh` (5 without `--no-verify`, 4 with); 18 checks depend on those fixture commits; 10 history or remote checks covered (8 removed, 1 retained, 1 owner-gated); 136 total checks at HEAD (73 NEW, 63 REG); 2 broken Family B checks and 5 broken Family A checks match the measured failures. After the 8 removals the default clean run records 127 passes and 0 failures with the owner-gated check skipping.

## Constants ledger

<!-- CONSTANTS-LEDGER:START -->
| Constant | Value | C-item | grep hits in spec file |
|---|---|---|---|
| `smoke.sh` | file | C-1 | 20 |
| `--no-verify` | flag | C-4 | 3 |
| `BRAIN79_OWNER_PYPI_PRECHECK` | env var | C-6 | 4 |
| `SKIP [NEW S3@pypi--distribution-0dbe8809 AC-7] owner-gated: set BRAIN79_OWNER_PYPI_PRECHECK=1 to run` | skip line | C-6 | 1 |
| `127` | pass floor | C-8 | 1 |
| `${SPEC79_SKILL_DIR:-$HOME/.agents/skills/spec79}/scripts/validate_spec.sh` | validator path | C-9 | 3 |
| `handoff_hygiene` | doctor category | C-10 | 2 |
| `git_hooks` | doctor category | C-10 | 3 |
| `git_merge_driver` | doctor category | C-10 | 2 |
| `scripts/smoke_pypi_ac7_gate.sh` | helper script | C-6 | 4 |
| `scripts/smoke_spec79_validators.sh` | helper script | C-9 | 4 |
| `scripts/smoke_doctor_filter.sh` | helper script | C-10 | 4 |
| `scripts/smoke_gate_lib.sh` | helper library | C-7 | 5 |
| `scripts/smoke_gitleaks_verify.sh` | helper script | C-25 | 4 |
| `smoke_pypi_ac7_check` | library function | C-7 | 2 |
| `smoke_doctor_result` | library function | C-10 | 3 |
| `b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5` | darwin_arm64 sha256 | C-25 | 1 |
| `dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709` | darwin_x64 sha256 | C-25 | 1 |
| `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` | linux_x64 sha256 | C-25 | 1 |
| `e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080` | linux_arm64 sha256 | C-25 | 1 |
| `tests/test_smoke_gate_integrity.py` | test module | C-11 | 22 |
| `test_smoke_diff_checks_use_fixed_commit_pair` | test name | C-12 | 3 |
| `test_smoke_commit_commands_use_no_verify` | test name | C-13 | 3 |
| `test_scanner_rejects_moving_range_and_accepts_fixed_pair` | test name | C-14 | 3 |
| `test_scanner_rejects_bare_commit_and_accepts_no_verify` | test name | C-15 | 3 |
| `ubuntu-latest` | runner | C-16 | 3 |
| `actions/checkout@v7` | action pin | C-16 | 3 |
| `fetch-depth: 0` | checkout input | C-16 | 2 |
| `astral-sh/setup-uv@v10.4.0` | action pin | C-16 | 3 |
| `uv sync --group dev` | CI step | C-16 | 2 |
| `bash smoke.sh` | CI step | C-16 | 5 |
| `test_ci_workflow_has_full_history_smoke_job` | test name | C-17 | 3 |
| `test_pypi_ac7_is_owner_gated` | test name | C-18 | 3 |
| `test_smoke_portability_guards` | test name | C-19 | 3 |
| `bash scripts/gate-test.sh` | full-suite command | C-20 | 3 |
| `tests/test_generator_process_rules.py` | test path | C-21 | 4 |
| `WIKI_SYNTHESIS_ARTICLES` | test constant | C-21 | 1 |
| `brain79.__version__` | version source | C-21 | 2 |
| `tests/test_phase22_fts5_index.py` | test path | C-22 | 4 |
| `tomllib` | parser | C-22 | 3 |
| `[project].dependencies` | TOML path | C-22 | 1 |
| `test_smoke_removed_tags_and_reg_check_wiring` | test name | C-23 | 3 |
| `test_stale_baseline_repairs_are_structural` | test name | C-24 | 3 |
| `test_gitleaks_checksum_map_has_four_assets` | test name | C-26 | 3 |
<!-- CONSTANTS-LEDGER:END -->

## Open choices

| OC | C | reading1 | reading2 | adopted |
|---|---|---|---|---|
| OC-1 | C-10 | retain the existing version-parity and ADR-025/file/lint assertions while adding the helper doctor result call | replace the whole doctor check with the helper result and drop existing assertions | reading1 |

## Amendments

- Baseline: chars=19943; lines=152
- Preflight measurement, recorded at the first freeze-bound draft and updated at pass-1 saturation or the round-1 verdict: preflight applied; pass-1 outcome: saturated (round 1 NOT-READY, 16 credits above budget 10)
- NOT-READY redraft: C-1, C-2, C-3, C-4, C-5, C-6, C-7, C-8, C-9, C-10, C-11, C-12, C-13, C-14, C-15, C-16, C-17, C-18, C-19, C-20, C-21, C-22, C-23, C-24 (round 1 NOT-READY: removed unmerged fixed-commit smoke checks, made scanner syntactic for shallow pytest jobs, added helper-script behavioral tests and dedicated ACs for removed tags and stale-baseline repairs)
- Shadow probe: applied; witnesses=18 (pass-1 dispatch point; mandated model opencode-go/subq-savant-1.4-free returned HTTP 410 ModelDeprecated, so the probe ran on substitute opencode-go/subq-savant-1.5; witnesses resolved into C-1/C-4/C-6..C-10/C-12/C-13/C-16..C-19 before pass-1 dispatch)
- NOT-READY redraft: C-2, C-6, C-7, C-8, C-9, C-10, C-11, C-18, C-19, C-21, C-24 (round 2 NOT-READY: moved test-dependent ACs to S2/S3 slices, made C-10 fail on filter output, added smoke_gate_lib.sh behavioral tests for owner gate and doctor checks, aligned C-21 and C-24 version source wording)
- Shadow probe: skipped; witnesses=0 (fresh pass-1 redispatch after round-2 NOT-READY; prior probe witnesses resolved)
- NOT-READY redraft: C-2, C-8, C-9, C-10, C-14, C-16, C-18, C-19, C-25, C-26 (round 3 NOT-READY: added per-asset gitleaks checksum map C-25/C-26 and AC-12, narrowed C-2 to git history assertions, extended C-14/C-18/C-19 fixtures, updated guarantee inventory and rollback paths)
- Shadow probe: skipped; witnesses=0 (fresh pass-1 redispatch after round-3 NOT-READY; witness set from prior probes resolved)
- NOT-READY redraft: C-7, C-10, C-11, C-14, C-15, C-19, C-25, C-26 (round 4 NOT-READY: fixed C-range invariant, added scanner context cases, checksum verify helper with mismatch and out-of-map behavior tests, pinned library source ordering, tightened empty-dir validator absence test, aligned guarantee inventory wording)
- Shadow probe: skipped; witnesses=0 (fresh pass-1 redispatch after round-4 NOT-READY; witness set from prior probes resolved)
- Shadow probe: skipped; witnesses=0 (pass-2 dispatch point; one-line C-4 enforcement clarification and dossier guarantee-row alignment)
- Shadow probe: applied; witnesses=32 (fresh pass-1 dispatch point after NOT-READY redraft; model opencode-go/subq-savant-1.5; witnesses resolved into C-1, C-3, C-4, C-6..C-10, C-12..C-19, C-21..C-24 before round-2 dispatch)

- Owner approval delegation: owner xilax79 explicitly delegated approval in the triggering instruction 'once everything is approved by the reviewer, run squad79 again'; after the pass-2 PASS the approval is applied through scripts/close_spec.sh on the same instruction, not by hand edit.
- Latitude tags in force at approval: none.
- Shadow probe model note: the mandated probe model opencode-go/subq-savant-1.4-free returned HTTP 410 ModelDeprecated on both attempts; the two applied probes used opencode-go/subq-savant-1.5, and later dispatch points were logged skipped with witnesses=0.
- Amendment (2026-12-27, mid-approved-life, ref-only closure-gate fix): AC-1 Test ref changed from `bash smoke.sh; Hostile: hook-v2-fixture-commit` to `smoke.sh::clean-tree-smoke-gate; Hostile: hook-v2-fixture-commit` (no pytest node runs the whole clean-tree smoke gate because the dossier rejected running `bash smoke.sh` inside pytest; the `::` split keeps the runnable script as the file part while the hostile class tag stays); AC-7 Test ref changed from `uv run pytest -q tests/test_smoke_gate_integrity.py; Hostile: missing-gate-module` to `tests/test_smoke_gate_integrity.py::test_smoke_gate_module_and_helpers_exist; Hostile: missing-gate-module` and the minimal real test `tests/test_smoke_gate_integrity.py::test_smoke_gate_module_and_helpers_exist` was added to assert C-11 (module plus five helper scripts exist; run evidence on 2026-12-27: `uv run pytest -q tests/test_smoke_gate_integrity.py::test_smoke_gate_module_and_helpers_exist` printed `1 passed in 0.11s`, and the full file `tests/test_smoke_gate_integrity.py` plus `tests/test_pypi_workflow.py` printed `18 passed in 3.56s`). No C-item, invariant, slice, AC body, or verification_commands text changed.

- 2026-12-26: Lifecycle transition to approved via close_spec.sh; Reason: owner approval via close_spec.sh; Re-freeze: Yes - see frozen_sha256 -
- 2026-12-27: Lifecycle transition to implemented via close_spec.sh; Reason: Aprobado con OK; Re-freeze: Yes - see frozen_sha256 -
## Adversarial review ledger

| Pass | Reviewer | Verdict | Blockers | Majors | Minors | Credits | Budget | Dispositions |
|---|---|---|---|---|---|---|---|---|
| - | - | - | - | - | - | - | - | - |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | NOT-READY | 1 | 6 | 1 | 16 | 10 | MINOR-TO-DOSSIER(SP-8) |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | NOT-READY | 0 | 5 | 2 | 10 | 10 | MINOR-TO-DOSSIER(SP-14); MINOR-TO-DOSSIER(SP-15) |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | NOT-READY | 1 | 6 | 2 | 16 | 10 | MINOR-TO-DOSSIER(SP-8); MINOR-TO-DOSSIER(SP-9) |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | NOT-READY | 0 | 7 | 1 | 14 | 10 | MINOR-TO-DOSSIER(SP-8) |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | CHANGES | 0 | 1 | 0 | 2 | 10 | PATCH(C-4) |
| 2 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 0 | 0 | 6 | none |
| 1 | pi/opencode-go/deepseek-v4.1-flash@high | PASS | 0 | 0 | 0 | 0 | 10 | none |

- Minor SP-8: stale E-rows wording removed from the Undecided behavior bullet.

- Minor SP-14: stability rule wording in the dossier clarified to cover delivery-branch ancestry as well as origin main.
- Minor SP-15: helper-script reference wording clarified to two specific helpers.

- Minor SP-8: stale dossier line references and ledger counts refreshed during the redraft.

## Closure checklist

- [x] Closure motive: Aprobado con OK
- [x] Evidence pruned at closure: dispatch-round-1.txt, dispatch-round-2.txt, dispatch-round-3.txt, dispatch-round-4.txt, dispatch-round-5.txt, dispatch-round-6.txt, dispatch-round-7.txt
- [x] Evidence remainder archived to specs/archive/2026-12-smoke-gate-integrity/evidence/
- [x] Dossier pointer resolves after archive move
