"""CLI entry point for the SPEC-018 scale stress test and performance envelope harness."""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

# Ensure repository root is importable when invoked as `python scripts/run_scale_benchmark.py`
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks.scale.concurrency import simulate_concurrent_prs
from benchmarks.scale.evaluator import (
    SCHEMA_VERSION,
    WaiverError,
    evaluate_results,
    load_and_validate_waivers,
    render_markdown_report,
)
from benchmarks.scale.footprint import collect_context_footprint
from benchmarks.scale.generator import GeneratorDefectError, generate_workload
from benchmarks.scale.hotpath import collect_host_fingerprint, measure_hotpath_suite
from benchmarks.scale.models import GeneratedWorkload
from benchmarks.scale.retrieval import (
    evaluate_anchor_retrieval,
    evaluate_retrieval,
    generate_synthetic_queries,
    load_anchor_queries,
)
from benchmarks.scale.soak import measure_mcp_soak
from benchmarks.scale.tiers import SCALE_TIERS

_VALID_MODES = ("generate", "measure", "concurrency", "evaluate", "all")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="run_scale_benchmark.py",
        description="SPEC-018 scale stress test and performance envelope harness.",
    )
    parser.add_argument("--mode", required=True, help=f"One of: {', '.join(_VALID_MODES)}")
    parser.add_argument("--tiers", default="S,M", help="Comma-separated scale tiers")
    parser.add_argument("--seed", default="42", help="Integer RNG seed")
    parser.add_argument("--fixed-date", default="2026-01-15", help="ISO date YYYY-MM-DD")
    parser.add_argument("--repeat", type=int, default=15, help="Measured repeats per operation")
    parser.add_argument("--timeout-s", type=float, default=600.0, help="Per-operation timeout (s)")
    parser.add_argument("--out", required=True, help="Output directory for results and workspaces")
    parser.add_argument("--waivers-file", default=None, help="Optional accepted-ADR waivers JSON")
    parser.add_argument("--fail-on-breach", action="store_true", help="Exit 1 on gating breach")
    parser.add_argument("--keep-workspaces", action="store_true", help="Retain temp workspaces")
    parser.add_argument("--skip-concurrency", action="store_true", help="Skip concurrency simulation")
    parser.add_argument("--skip-soak", action="store_true", help="Skip MCP stdio soak")
    parser.add_argument("--skip-anchor", action="store_true", help="Skip vendored anchor retrieval")
    return parser.parse_args(argv)


def _validate_args(args: argparse.Namespace) -> tuple[list[str], int, Path]:
    if args.mode not in _VALID_MODES:
        raise ValueError(f"Unknown --mode {args.mode!r}; expected one of {_VALID_MODES}")

    tiers = [t.strip() for t in str(args.tiers).split(",") if t.strip()]
    if not tiers:
        raise ValueError("--tiers must specify at least one tier")
    for t in tiers:
        if t not in SCALE_TIERS:
            raise ValueError(f"Unknown tier {t!r}; valid tiers: {', '.join(SCALE_TIERS)}")

    try:
        seed = int(args.seed)
    except ValueError as exc:
        raise ValueError(f"--seed must be an integer, got {args.seed!r}") from exc

    try:
        datetime.strptime(args.fixed_date, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"--fixed-date must be YYYY-MM-DD, got {args.fixed_date!r}") from exc

    out_dir = Path(args.out)
    if not out_dir.parent.exists():
        raise ValueError(f"Parent directory of --out does not exist: {out_dir.parent}")

    return tiers, seed, out_dir


def _build_environment(seed: int, fixed_date: str, tiers: list[str]) -> dict[str, Any]:
    fp = collect_host_fingerprint()
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT, text=True
        ).strip()
    except Exception:
        sha = "unknown"
    return {
        **asdict(fp),
        "repo_commit": sha,
        "seed": seed,
        "fixed_date": fixed_date,
        "tier_parameters": {
            t: {
                "articles": SCALE_TIERS[t].articles,
                "source_files": SCALE_TIERS[t].source_files,
                "git_commits": SCALE_TIERS[t].git_commits,
                "adrs": SCALE_TIERS[t].adrs,
            }
            for t in tiers
        },
    }


def _warm_up_workload(workload: GeneratedWorkload, *, timeout_s: float) -> None:
    """Run one persisting warm-up so measured tiers start with populated caches (Q-2).

    ``session_commit`` remains the sole automatic writer of both derived caches;
    this harness-owned invocation is a handoff-only commit in the generated repo.
    Raises ``RuntimeError`` when the commit fails or a cache is still absent.
    """
    payload = {
        "handoff": {
            "session_type": "feature",
            "summary": "Scale benchmark warm-up.",
            "completed_work": ["benchmark warm-up"],
            "pending_work": ["benchmark measurement"],
            "boot_instruction": "run benchmark measurement",
        }
    }
    cmd = [
        sys.executable, "-m", "brain79",
        "--project-root", str(workload.repo_dir),
        "session-commit", "--stdin",
    ]
    proc = subprocess.run(
        cmd,
        cwd=workload.repo_dir,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=timeout_s,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"benchmark warm-up session-commit exited {proc.returncode}: "
            f"{(proc.stderr or proc.stdout).strip()[:500]}"
        )
    cache_dir = workload.repo_dir / ".brain-79" / ".cache"
    missing = [
        name for name in ("content-hashes.json", "fts5.sqlite3")
        if not (cache_dir / name).is_file()
    ]
    if missing:
        raise RuntimeError(f"benchmark warm-up did not populate caches: {missing}")


def _write_partial(out_dir: Path, results: dict[str, Any], evaluation: dict[str, Any] | None) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if evaluation is not None:
        (out_dir / "report.md").write_text(
            render_markdown_report(results, evaluation), encoding="utf-8"
        )


def main(argv: list[str] | None = None) -> int:
    """Run the SPEC-018 scale benchmark CLI and return POSIX exit code."""
    try:
        args = _parse_args(argv)
        tiers, seed, out_dir = _validate_args(args)
        out_dir = out_dir.resolve()
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    except ValueError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 2

    results: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "environment": _build_environment(seed, args.fixed_date, tiers),
        "tiers": {},
    }
    evaluation: dict[str, Any] | None = None
    active_workloads: list[GeneratedWorkload] = []

    def _handle_sigint(signum: int, frame: Any) -> None:
        _ = (signum, frame)
        try:
            _write_partial(out_dir, results, evaluation)
        except OSError:
            pass
        sys.exit(130)

    signal.signal(signal.SIGINT, _handle_sigint)

    phase22_gating_active = bool(
        args.fail_on_breach
        and args.mode in {"measure", "evaluate"}
        and set(tiers) == {"M", "L"}
    )

    try:
        waivers = None
        if args.waivers_file:
            waivers = load_and_validate_waivers(Path(args.waivers_file), project_root=_REPO_ROOT)

        if args.mode == "evaluate":
            results_path = out_dir / "results.json"
            if not results_path.is_file():
                sys.stderr.write(f"Error: missing results.json at {results_path}\n")
                return 1
            try:
                results = json.loads(results_path.read_text(encoding="utf-8"))
                evaluation = evaluate_results(
                    results, waivers=waivers, project_root=_REPO_ROOT,
                    phase22_budget_gating=phase22_gating_active,
                )
            except (json.JSONDecodeError, ValueError) as exc:
                sys.stderr.write(f"Error evaluating results: {exc}\n")
                return 1
            _write_partial(out_dir, results, evaluation)
        else:
            for tier_name in tiers:
                ws_dir = out_dir / f"workspace_{tier_name}"
                workload = generate_workload(
                    tier=tier_name,
                    seed=seed,
                    fixed_date=args.fixed_date,
                    out_dir=ws_dir,
                )
                active_workloads.append(workload)
                if args.mode in {"measure", "all"} and tier_name in {"M", "L"}:
                    try:
                        _warm_up_workload(workload, timeout_s=args.timeout_s)
                    except (RuntimeError, subprocess.TimeoutExpired) as exc:
                        sys.stderr.write(f"Benchmark warm-up failed for tier {tier_name}: {exc}\n")
                        _write_partial(out_dir, results, evaluation)
                        return 1
                tier_entry: dict[str, Any] = {
                    "articles": workload.tier.articles,
                    "source_files": workload.tier.source_files,
                    "lint_clean": len(workload.allowlisted_lint_issues) == 0,
                }

                if args.mode in {"measure", "all"}:
                    ops = (
                        ("orient_task",)
                        if tier_name == "XS" and args.repeat <= 1
                        else (
                            ("orient_task", "context", "search_common_no_rg", "lint_strict", "stats")
                            if tier_name == "XS" and args.repeat <= 2
                            else None
                        )
                    )
                    hot = measure_hotpath_suite(
                        workload=workload,
                        repeat=args.repeat,
                        timeout_s=args.timeout_s,
                        operations=ops,
                    )
                    tier_entry["hotpath"] = {k: asdict(v) for k, v in hot.items()}

                    if not args.skip_soak and tier_name in {"XS", "M", "L"}:
                        soak = measure_mcp_soak(
                            repo_dir=workload.repo_dir,
                            soak_calls=10 if tier_name == "XS" else 50,
                            repeat=min(args.repeat, 5),
                        )
                        tier_entry["soak"] = asdict(soak)

                    sample_src = sorted(workload.ground_truth.file_to_article.keys())[0]
                    fp = collect_context_footprint(
                        repo_dir=workload.repo_dir,
                        task="Review synthetic component architecture",
                        paths=(sample_src,),
                        article_count=workload.tier.articles,
                    )
                    tier_entry["footprint"] = asdict(fp)

                    queries = generate_synthetic_queries(
                        workload.ground_truth, seed=seed, per_class=1 if tier_name == "XS" else 5
                    )
                    if tier_name == "XS" and args.repeat <= 1:
                        queries = queries[:2]
                    ret = evaluate_retrieval(repo_dir=workload.repo_dir, queries=queries, top_n=10)
                    tier_entry["retrieval"] = {
                        "context": {k: asdict(v) for k, v in ret.context_by_class.items()},
                        "orient": {k: asdict(v) for k, v in ret.orient_by_class.items()},
                    }

                if args.mode in {"concurrency", "all"} and not args.skip_concurrency:
                    k_val = 4 if tier_name == "XS" else 50
                    conc_runs: list[tuple[str, str, float]] = [
                        ("squash_s1.1", "squash", 1.1),
                        ("squash_s0.0", "squash", 0.0),
                    ]
                    if tier_name in {"M", "L"}:
                        conc_runs.extend([
                            ("rebase_s1.1", "rebase", 1.1),
                            ("no_ff_s1.1", "no-ff", 1.1),
                        ])
                    conc_map: dict[str, Any] = {}
                    for label, c_mode, c_skew in conc_runs:
                        conc = simulate_concurrent_prs(
                            workload=workload,
                            k_prs=k_val,
                            zipf_skew=c_skew,
                            mode=c_mode,
                            seed=seed,
                        )
                        conc_map[label] = {
                            **asdict(conc),
                            "unresolved_index_or_lock_conflicts": (
                                conc.conflicts_by_file["INDEX.md"] + conc.conflicts_by_file["drift.lock"]
                            ),
                            "re_verified_share": round(conc.re_verification_count / max(1, conc.total_prs), 4),
                        }
                    tier_entry["concurrency"] = conc_map

                results["tiers"][tier_name] = tier_entry
                if args.mode in {"measure", "concurrency", "all"}:
                    _write_partial(out_dir, results, evaluation)
                if args.mode != "generate" and not args.keep_workspaces:
                    workload.cleanup()

            if args.mode in {"measure", "concurrency", "all"}:
                if not args.skip_anchor and args.mode == "all":
                    anchor_queries = load_anchor_queries()
                    anchor_ret = evaluate_anchor_retrieval(queries=anchor_queries, top_n=10)
                    results["anchor_retrieval"] = {
                        "context": {k: asdict(v) for k, v in anchor_ret.context_by_class.items()},
                        "orient": {k: asdict(v) for k, v in anchor_ret.orient_by_class.items()},
                    }
                evaluation = evaluate_results(
                    results, waivers=waivers, project_root=_REPO_ROOT,
                    phase22_budget_gating=phase22_gating_active,
                )
                results["evaluation"] = evaluation
                _write_partial(out_dir, results, evaluation)

        if args.fail_on_breach and evaluation is not None:
            if phase22_gating_active:
                if not evaluation.get("phase22_gating", {}).get("passed"):
                    return 1
                for tier_name in ("M", "L"):
                    for op in results.get("tiers", {}).get(tier_name, {}).get("hotpath", {}).values():
                        if op.get("status") == "timeout":
                            return 1
            else:
                for gating_tier in ("S", "M"):
                    for v in evaluation.get("verdicts", {}).get(gating_tier, {}).values():
                        if v.get("status") in {"BREACH", "UNSTABLE", "MISSING"}:
                            return 1
                for td in results.get("tiers", {}).values():
                    for op in td.get("hotpath", {}).values():
                        if op.get("status") == "timeout":
                            return 1

        return 0
    except GeneratorDefectError as exc:
        if results.get("tiers"):
            try:
                _write_partial(out_dir, results, evaluation)
            except OSError:
                pass
        sys.stderr.write(f"Generator defect (workspace retained): {exc}\n")
        return 1
    except WaiverError as exc:
        if results.get("tiers"):
            try:
                _write_partial(out_dir, results, evaluation)
            except OSError:
                pass
        sys.stderr.write(f"Waiver validation error: {exc}\n")
        return 1
    except OSError as exc:
        sys.stderr.write(f"I/O error: {exc}\n")
        try:
            _write_partial(out_dir, results, evaluation)
        except OSError:
            pass
        return 3
    except KeyboardInterrupt:
        try:
            _write_partial(out_dir, results, evaluation)
        except OSError:
            pass
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
