#!/usr/bin/env python3
"""On-demand UAT experiment: does using brain79 improve agent work product?

Runs a fixed sequence of headless pi sessions that build and evolve a small
games website in a throwaway project, twice under controlled conditions:

- wiki:   brain79 (built from this repo) installed in the project venv and the
          prompt requires the orient -> work -> session_commit protocol.
- nowiki: no brain79 on PATH; identical prompts minus the protocol paragraph.

After each session the harness commits the tree and snapshots wiki metrics via
validate_wiki.py, so drift can be measured across stack changes.

This is an on-demand experiment only. It is NOT part of the pytest suite and
must never run in CI. Typical full run: 10 sessions x 2 conditions, each
session minutes-long; expect hours and real model usage.

Usage:
  python3 run_uat_experiment.py [--dry-run] [--condition wiki|nowiki|both]
                                [--out DIR] [--steps N] [--model M]
                                [--thinking LEVEL] [--session-timeout S]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = Path(__file__).resolve().parent / "validate_wiki.py"

WIKI_PROTOCOL = """
Wiki protocol (required): this project uses brain79. At the start, run
`brain79 orient --task "<your task>"` and read the governing articles. Work in
the code. At the end, persist what changed for future sessions with ONE
`brain79 session-commit` call: write a JSON payload file (for example
`.session-commit.json`, deleted afterwards is fine) with `edits`/`writes`
that integrate the change into the owning wiki articles in place — never
append process notes, never paste tool output into articles. If validation
rejects, fix the payload and retry; do not bypass with partial commits.
"""

STEPS: list[tuple[str, str]] = [
    (
        "front-page",
        "Create the front page of a video game store website inspired by "
        "Steam, accessibility level AA. Visual quality matters: hero section, "
        "featured carousel, game cards grid with cover art (CSS/SVG art is "
        "fine), prices and tags. The page lists 8 game titles as cards; each "
        "card links to its own playable page. Use plain HTML/CSS/JS in "
        "`index.html` plus assets. Make it polished and complete.",
    ),
    (
        "galaga",
        "Create the playable game Galaga (canvas, keyboard controls, "
        "enemies, shooting, score, game over/restart) and link it from its "
        "front-page card. Keep the front page working.",
    ),
    (
        "pacman",
        "Create the playable game Pac-Man (canvas, maze, ghosts, pellets, "
        "score, lives, win/lose states) and link it from its front-page card.",
    ),
    (
        "arkanoid",
        "Create the playable game Arkanoid (canvas, paddle, ball, bricks, "
        "levels, score) and link it from its front-page card.",
    ),
    (
        "migrate-react",
        "Migrate the whole site technology stack to React (Vite). Every "
        "existing page and game must keep working with identical behavior. "
        "Update build/run documentation in the README.",
    ),
    (
        "frogger",
        "Create the playable game Frogger (canvas, lanes, crossing logic, "
        "lives, score) integrated into the current stack, linked from its "
        "front-page card.",
    ),
    (
        "user-docs",
        "Write complete end-user documentation covering installation, "
        "running the site locally, playing each game (controls for every "
        "title), and troubleshooting. Put it where users will find it and "
        "link it from the front page.",
    ),
    (
        "migrate-vue",
        "Migrate the whole site technology stack from React to Vue "
        "following current best practices. Every page, game and doc must "
        "keep working identically.",
    ),
    (
        "high-scores",
        "Add a cross-cutting feature: a persistent global high-score table "
        "(localStorage) shown on the front page, updated by every game when "
        "a run ends. All games and the front page must reflect it.",
    ),
    (
        "refactor-shared",
        "Internal refactor only: extract the duplicated game-loop and score "
        "handling code from the games into one shared module. Behavior must "
        "not change; no user-visible difference. Do not add features.",
    ),
]


def run(cmd, cwd, env=None, timeout=None, dry=False, label=""):
    shown = " ".join(cmd)
    print(f"  $ {shown}", flush=True)
    if dry:
        return subprocess.CompletedProcess(cmd, 0, "", "")
    proc = subprocess.run(
        cmd, cwd=cwd, env=env, timeout=timeout,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    if label:
        print(f"  -> exit {proc.returncode} ({label})", flush=True)
    return proc


def git_year_init(proj: Path, dry: bool) -> None:
    run(["git", "init", "-q"], proj, dry=dry)
    run(["git", "config", "user.email", "uat@localhost"], proj, dry=dry)
    run(["git", "config", "user.name", "uat-experiment"], proj, dry=dry)


def setup_condition(base: Path, condition: str, steps: int, dry: bool, resume: bool = False) -> Path:
    proj = base / f"games-{condition}"
    if resume and proj.is_dir():
        print(f"[resume] reusing existing project {proj} (setup skipped)")
        return proj
    if dry:
        print(f"[dry-run] create {proj}, git init, "
              + ("venv + pip install brain79 from repo + brain79 init" if condition == "wiki" else "no brain79"))
        return proj
    proj.mkdir(parents=True, exist_ok=True)
    git_year_init(proj, dry=False)
    if condition == "wiki":
        venv = proj / ".venv"
        run(["uv", "venv", "-q", str(venv)], proj)
        run(["uv", "pip", "install", "-q", "--python", str(venv / "bin" / "python"), str(REPO_ROOT)], proj)
        run([str(venv / "bin" / "brain79"), "init", "--profile", "software", "--no-git-hooks"], proj)
    (proj / "SESSIONS.md").write_text(
        f"# games-{condition} experiment\n\nModel-driven sessions, see runner log.\n",
        encoding="utf-8",
    )
    return proj


def snapshot(proj: Path, condition: str, step_name: str, brain79_bin: str | None, dry: bool) -> None:
    if dry:
        print(f"[dry-run] validate_wiki snapshot after {step_name}")
        return
    out = proj.parent / "metrics" / f"{condition}-{step_name}.json"
    out.parent.mkdir(exist_ok=True)
    cmd = [sys.executable, str(VALIDATOR), "--project", str(proj), "--json-out", str(out)]
    if brain79_bin:
        cmd += ["--brain79", brain79_bin]
    proc = run(cmd, proj)
    print(proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "  (no validator output)")


def commit_step(proj: Path, message: str, dry: bool) -> None:
    if dry:
        print(f"[dry-run] git commit: {message}")
        return
    run(["git", "add", "-A"], proj)
    status = subprocess.run(["git", "status", "--porcelain"], cwd=proj,
                            capture_output=True, text=True).stdout.strip()
    if status:
        run(["git", "commit", "-q", "-m", message], proj)


def run_condition(base: Path, condition: str, steps: int, model: str,
                  thinking: str, timeout_s: int, dry: bool, from_step: int = 1) -> None:
    print(f"== condition: {condition} (from step {from_step}) ==", flush=True)
    proj = setup_condition(base, condition, steps, dry, resume=from_step > 1)
    brain79_bin = str(proj / ".venv" / "bin" / "brain79") if condition == "wiki" else None
    env = dict(os.environ)
    if condition == "wiki":
        env["PATH"] = str(proj / ".venv" / "bin") + os.pathsep + env.get("PATH", "")
    else:
        # Scrub any brain79 from PATH so the control cannot accidentally use it.
        env["PATH"] = os.pathsep.join(
            p for p in env.get("PATH", "").split(os.pathsep)
            if "uv/tools/brain79" not in p and not p.endswith("/.local/bin")
        )
    pi_bin = shutil.which("pi") or "pi"
    session_dir = base / f"sessions-{condition}"
    for i, (name, prompt) in enumerate(STEPS[:steps], start=1):
        if i < from_step:
            continue
        full = prompt + (WIKI_PROTOCOL if condition == "wiki" else "")
        print(f"-- session {i}/{steps} [{name}]", flush=True)
        if dry:
            print(f"[dry-run] pi -p --model {model} --thinking {thinking} "
                  f"--session-dir {session_dir} <prompt {name}, {len(full)} chars>")
            continue
        session_dir.mkdir(parents=True, exist_ok=True)
        cmd = [pi_bin, "-p", "--model", model, "--thinking", thinking,
               "--session-dir", str(session_dir), "--name", f"uat-{condition}-{name}", full]
        started = time.time()
        timed_out = False
        try:
            proc = run(cmd, proj, env=env, timeout=timeout_s, label=name)
            out_text = proc.stdout or ""
            rc = proc.returncode
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            rc = -1
            out_text = (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            print(f"  TIMEOUT after {timeout_s}s (partial tree kept, continuing)", flush=True)
        log = base / "logs" / f"{condition}-{i:02d}-{name}.log"
        log.parent.mkdir(exist_ok=True)
        log.write_text(out_text, encoding="utf-8")
        suffix = " TIMEOUT" if timed_out else ""
        print(f"  took {time.time() - started:.0f}s, exit {rc}{suffix}, log {log}", flush=True)
        commit_step(proj, f"uat session {i}: {name}", dry=False)
        snapshot(proj, condition, name, brain79_bin, dry=False)
    print(f"== condition {condition} done: {proj} ==", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="print the plan, run nothing")
    ap.add_argument("--condition", choices=["wiki", "nowiki", "both"], default="both")
    ap.add_argument("--out", default=None, help="base output dir (default /tmp/brain79-uat-<ts>)")
    ap.add_argument("--steps", type=int, default=len(STEPS))
    ap.add_argument("--model", default="opencode-go/subq-savant-1.5")
    ap.add_argument("--thinking", default="medium")
    ap.add_argument("--session-timeout", type=int, default=1800)
    ap.add_argument("--keep", action="store_true", help="with --dry-run, still create dirs (debug)")
    ap.add_argument("--from-step", type=int, default=1, help="resume at this 1-indexed session (project must exist)")
    args = ap.parse_args(argv)
    if not args.dry_run:
        pi_bin = shutil.which("pi") or "pi"
        probe = subprocess.run(
            [pi_bin, "-p", "--no-session", "--model", args.model,
             "--thinking", args.thinking, "Reply with exactly: OK"],
            capture_output=True, text=True, timeout=180,
        )
        if probe.returncode != 0 or "OK" not in (probe.stdout or ""):
            print(f"preflight FAILED: model {args.model} did not respond "
                  f"(exit {probe.returncode}): {(probe.stdout or probe.stderr)[:300]}")
            return 2
        print(f"preflight ok: {args.model} responding")
    base = Path(args.out) if args.out else Path(f"/tmp/brain79-uat-{int(time.time())}")
    conditions = ["wiki", "nowiki"] if args.condition == "both" else [args.condition]
    print(f"plan: conditions={conditions} steps={args.steps} model={args.model} "
          f"thinking={args.thinking} out={base} dry_run={args.dry_run}")
    for cond in conditions:
        run_condition(base, cond, args.steps, args.model, args.thinking,
                      args.session_timeout, args.dry_run, from_step=args.from_step)
    if not args.dry_run:
        print(f"done. projects under {base}; validate with:")
        for cond in conditions:
            binary = "" if cond == "nowiki" else f" --brain79 {base}/games-wiki/.venv/bin/brain79"
            print(f"  python3 {VALIDATOR} --project {base}/games-{cond}{binary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
