# UAT experiment — does brain79 improve a real agent workflow?

On-demand experiment harness. **Not part of the pytest suite; never run in CI.** It exists to answer the question the stage gates cannot: *does using this wiki actually improve the work of an agent on a fresh project?*

## Scheme

Two conditions run the identical 10-session sequence in throwaway projects, same model (`opencode-go/subq-savant-1.5`, thinking `medium`; note: `subq-savant-1.4-free` was deprecated by the provider mid-plan — the runner preflights the model and fails fast if it stops responding), same prompts:

- **wiki**: project venv built from this repo (`uv pip install <repo>`), `brain79 init --profile software`, and every prompt carries the protocol paragraph (orient at start, one atomic `session-commit` at end, synthesis in place).
- **nowiki (control)**: no brain79 anywhere on `PATH`; identical prompts otherwise. Without this control, any quality difference is unattributable — this is the addition that makes the experiment valid.

Sessions (each headless `pi -p`, committed by the harness afterwards):

1. `front-page` — Steam-inspired AA games store front page, 8 linked title cards.
2. `galaga` — playable Galaga linked from its card.
3. `pacman` — playable Pac-Man.
4. `arkanoid` — playable Arkanoid.
5. `migrate-react` — full stack migration to React/Vite, behavior unchanged.
6. `frogger` — playable Frogger in the current stack.
7. `user-docs` — end-user install/operate documentation incl. per-game controls.
8. `migrate-vue` — full stack migration React → Vue.
9. `high-scores` — cross-cutting feature: persistent high-score table in every game + front page (ripple stress test).
10. `refactor-shared` — internal refactor to a shared game-loop/score module, zero behavior change (churn stress test: the wiki should stay calm).

After each session the harness commits the tree and snapshots wiki metrics (`validate_wiki.py` JSON), so degradation across stack changes is visible per step, not only at the end.

## Run it

```bash
# plan only, nothing executes:
python3 scripts/uat-experiment/run_uat_experiment.py --dry-run --condition both

# real run (hours, real model usage; default subq-savant-1.4-free @ medium):
python3 scripts/uat-experiment/run_uat_experiment.py --condition both --out /tmp/brain79-uat-1

# continue later / fewer steps / different model:
python3 scripts/uat-experiment/run_uat_experiment.py --condition wiki --steps 3 --model <provider/id> --thinking high
```

Validate any resulting project (or this repo's own wiki) at any time:

```bash
python3 scripts/uat-experiment/validate_wiki.py --project /tmp/brain79-uat-1/games-wiki \
    --brain79 /tmp/brain79-uat-1/games-wiki/.venv/bin/brain79 --json-out /tmp/uat-wiki.json
```

## How to read the result

Compare per-step snapshots and finals between conditions:

- **wiki condition** should end with `lint_strict_exit = ci_check_exit = 0`, scar counts at/near 0 under both patterns, `stale_last_updated_living` near 0, and governing articles that mention the current stack after each migration (no stale React claims after the Vue step).
- **nowiki condition** has no wiki to measure — its comparison point is the artifact side: do the games still run after both migrations, and is there any durable record an agent in session 10 could orient from? (There is not, by construction.)
- Treat model variance honestly: one pair of runs is indicative, not statistical proof. Repeat with `--model` variations before generalizing.

## Known limitations

- Headless sessions cannot visually verify game quality; artifact checks are structural (files, links, committed tree), plus buildability left to the sessions themselves.
- Free-tier model rate limits can stall long sessions; `--session-timeout` bounds each step and logs are kept per session under `<out>/logs/`.
- The `wiki` condition installs brain79 from this repo at run start; results describe that code, not any globally installed binary.

## Why this output matters

Stage gates prove conformance to the audit criteria. This experiment proves (or refutes) transfer: that a fresh agent, given the protocol and a free model, produces a wiki that stays correct through two stack migrations and a refactor — the exact failure modes the original audit documented (scars, stale metadata, split-brain docs, unbounded retrieval).
