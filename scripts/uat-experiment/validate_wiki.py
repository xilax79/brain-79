#!/usr/bin/env python3
"""Score a project wiki against the original audit's quality criteria.

Read-only measurements (plus brain79 lint/ci-check, which only read):
scar patterns (anchored audit pattern, unanchored process-token variant),
gate exits, stale last_updated over living articles, article count/bytes,
ADR applies_to violations, orient cap/budget spot checks, and governed
source coverage from drift.lock. Emits a human summary and optional JSON.

Usage:
  python3 validate_wiki.py --project DIR [--brain79 PATH] [--json-out FILE]
Exit code is informational (0 = measured ok, 1 = wiki absent or a gate red).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

AUDIT_PATTERN = re.compile(
    r"^(SPEC-[0-9A-Za-z]+|Phase \d+ (closure|fix-|S\d|Stage|distillation))|digests? restamped"
)
PROCESS_TOKEN = re.compile(
    r"(fix-s\d-c\d|added public symbol|changed public signature for|"
    r"has unresolved drift targeting|digests? restamped by|"
    r"Phase \d+ (closure|distillation)|SPEC-\d{6}.*(closure|distillation|fix-s))"
)
LIVING_DIRS = ["product", "architecture", "features", "decisions", "topics"]


def count_pattern(root: Path, pattern: re.Pattern) -> tuple[int, int]:
    hits = articles = 0
    wiki = root / ".brain-79"
    for d in LIVING_DIRS:
        for p in (wiki / d).glob("*.md"):
            found = False
            in_fence = False
            for line in p.read_text(errors="ignore").splitlines():
                if line.strip().startswith("```"):
                    in_fence = not in_fence
                    continue
                if not in_fence and pattern.search(line):
                    hits += 1
                    found = True
            articles += 1 if found else 0
    return hits, articles


def stale_last_updated(root: Path) -> tuple[int, int, list[str]]:
    stale: list[str] = []
    total = 0
    for d in LIVING_DIRS:
        for p in sorted((root / ".brain-79" / d).glob("*.md")):
            m = re.search(r"^last_updated:\s*(\d{4}-\d{2}-\d{2})",
                          p.read_text(errors="ignore"), re.M)
            if not m:
                continue
            total += 1
            rel = f".brain-79/{d}/{p.name}"
            last = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel],
                                  cwd=root, capture_output=True, text=True).stdout.strip()
            if last and m.group(1) < last:
                stale.append(f"{rel} ({m.group(1)} < {last})")
    return len(stale), total, stale


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True)
    ap.add_argument("--brain79", default="brain79", help="brain79 binary to run gates with")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    root = Path(args.project)
    wiki = root / ".brain-79"
    result: dict = {"project": str(root), "wiki_present": wiki.is_dir()}
    if not wiki.is_dir():
        print(f"wiki: ABSENT in {root}")
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(result, indent=1), encoding="utf-8")
        return 1

    def gate(*cmd: str) -> int:
        return subprocess.run([args.brain79, *cmd], cwd=root,
                              capture_output=True, text=True).returncode

    result["lint_strict_exit"] = gate("lint", "--strict")
    result["ci_check_exit"] = gate("ci-check", "--enforcement", "strict")
    a_hits, a_arts = count_pattern(root, AUDIT_PATTERN)
    t_hits, t_arts = count_pattern(root, PROCESS_TOKEN)
    result["scars_audit_pattern"] = {"lines": a_hits, "articles": a_arts}
    result["process_tokens_unanchored"] = {"lines": t_hits, "articles": t_arts}
    stale, total_lu, stale_list = stale_last_updated(root)
    result["stale_last_updated_living"] = {"stale": stale, "total": total_lu, "examples": stale_list[:10]}
    md_files = list(wiki.rglob("*.md"))
    result["articles_md_files"] = len(md_files)
    result["wiki_bytes"] = sum(p.stat().st_size for p in md_files)
    adr_applies = 0
    for p in (wiki / "decisions").glob("*.md"):
        head = p.read_text(errors="ignore").split("---", 2)
        if len(head) >= 3 and re.search(r"^applies_to:", head[1], re.M):
            adr_applies += 1
    result["adr_applies_to_violations"] = adr_applies
    drift = wiki / "drift.lock"
    result["drift_lock_present"] = drift.is_file()

    orient = {"task_chars": None, "cap2_blocks": None, "cap8_blocks": None}
    for cap, key in [(2, "cap2_blocks"), (8, "cap8_blocks")]:
        proc = subprocess.run(
            [args.brain79, "orient", "--task", "session commit and ripple validation",
             "--max-articles", str(cap)],
            cwd=root, capture_output=True, text=True)
        orient[key] = proc.stdout.count("=== Article:")
        if key == "cap2_blocks":
            orient["task_chars"] = len(proc.stdout)
    result["orient_spot"] = orient

    print(f"wiki: present | lint={result['lint_strict_exit']} ci_check={result['ci_check_exit']}")
    print(f"scars audit-pattern: {a_hits} lines/{a_arts} articles | "
          f"process-tokens unanchored: {t_hits}/{t_arts}")
    print(f"stale last_updated (living): {stale}/{total_lu}")
    print(f"articles(md)={result['articles_md_files']} bytes={result['wiki_bytes']} "
          f"adr_applies_to={adr_applies}")
    print(f"orient spot: chars={orient['task_chars']} cap2={orient['cap2_blocks']} cap8={orient['cap8_blocks']}")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    gates_ok = result["lint_strict_exit"] == 0 and result["ci_check_exit"] == 0
    return 0 if gates_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
