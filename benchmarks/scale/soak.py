"""Persistent MCP stdio server latency and soak RSS measurement (SPEC-018 R-2.2)."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from benchmarks.scale.hotpath import OperationStats, compute_operation_stats

# Thin stdio launcher that records the MCP server's OS PID before delegating
# to brain79 CLI (stdio JSON-RPC), leaving stdin/stdout completely untouched.
_MCP_PID_LAUNCHER = """
import os, runpy, sys
from pathlib import Path
pid_file = Path(sys.argv[1])
project_root = sys.argv[2]
pid_file.write_text(str(os.getpid()), encoding="utf-8")
sys.argv = ["brain79", "--project-root", project_root]
runpy.run_module("brain79", run_name="__main__")
"""


@dataclass(frozen=True)
class McpSoakResult:
    """Results from persistent MCP stdio server startup, tool calls, and soak."""

    startup_s: float
    orient_stats: OperationStats
    context_stats: OperationStats
    soak_calls: int
    call_latencies_s: tuple[float, ...]
    rss_before_bytes: int | None
    rss_mid_bytes: int | None
    rss_after_bytes: int | None
    rss_growth_bytes: int | None


def _sample_process_rss_bytes(pid: int | None) -> int | None:
    """Sample RSS in bytes for a running child PID via `ps` (POSIX)."""
    if pid is None or pid <= 0:
        return None
    try:
        proc = subprocess.run(
            ["ps", "-o", "rss=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            # `ps -o rss=` outputs KiB on both macOS and Linux
            return int(proc.stdout.strip()) * 1024
    except Exception:
        return None
    return None


def _read_pid_file(pid_file: Path) -> int | None:
    try:
        text = pid_file.read_text(encoding="utf-8").strip()
        return int(text) if text.isdigit() else None
    except Exception:
        return None


async def _run_mcp_soak_async(
    *,
    repo_dir: Path,
    soak_calls: int,
    repeat: int,
) -> McpSoakResult:
    with tempfile.TemporaryDirectory(prefix="brain79_soak_", ignore_cleanup_errors=True) as td:
        tmp_path = Path(td)
        sim_repo = tmp_path / "repo"
        shutil.copytree(repo_dir, sim_repo)
        pid_file = tmp_path / "mcp_server.pid"

        # Find an existing topic/product article for mixed write calls
        edit_target = "product/overview.md"
        topics = sorted((sim_repo / ".brain-79" / "topics").glob("*.md"))
        if topics:
            edit_target = f"topics/{topics[0].name}"

        transport = StdioTransport(
            command=sys.executable,
            args=["-c", _MCP_PID_LAUNCHER, str(pid_file), str(sim_repo)],
            cwd=str(sim_repo),
        )

        t_start = time.perf_counter()
        async with Client(transport) as client:
            startup_s = round(time.perf_counter() - t_start, 6)
            pid = _read_pid_file(pid_file)

            # Warm-up 1 call each
            await client.call_tool("brain79_orient", {"task": "Warmup orient"})
            await client.call_tool("brain79_context", {"task": "Warmup context"})

            orient_samples: list[float] = []
            for _ in range(repeat):
                t0 = time.perf_counter()
                await client.call_tool("brain79_orient", {"task": "Review ledger architecture"})
                orient_samples.append(time.perf_counter() - t0)

            context_samples: list[float] = []
            for _ in range(repeat):
                t0 = time.perf_counter()
                await client.call_tool(
                    "brain79_context",
                    {"task": "Review ledger telemetry", "paths": ["src/pkg_0000/mod_0000.py"]},
                )
                context_samples.append(time.perf_counter() - t0)

            rss_before = _sample_process_rss_bytes(pid)
            rss_mid: int | None = None
            mid_idx = max(1, soak_calls // 2)
            soak_latencies: list[float] = []

            for idx in range(soak_calls):
                mod = idx % 5
                if mod == 0:
                    tool_name = "brain79_orient"
                    tool_args: dict[str, object] = {"task": "Inspect component"}
                elif mod == 1:
                    tool_name = "brain79_context"
                    tool_args = {"task": "Inspect telemetry"}
                elif mod == 2:
                    tool_name = "brain79_search"
                    tool_args = {"query": "telemetry"}
                elif mod == 3:
                    tool_name = "brain79_edit"
                    tool_args = {
                        "path": edit_target,
                        "edits": [
                            {
                                "old_text": "[← Back to Index]",
                                "new_text": f"- Soak call {idx}.\n\n[← Back to Index]",
                            }
                        ],
                    }
                else:
                    tool_name = "brain79_lint"
                    tool_args = {}

                t0 = time.perf_counter()
                await client.call_tool(tool_name, tool_args)
                soak_latencies.append(round(time.perf_counter() - t0, 6))
                if idx + 1 == mid_idx:
                    rss_mid = _sample_process_rss_bytes(pid)

            rss_after = _sample_process_rss_bytes(pid)

    rss_growth = (
        (rss_after - rss_before)
        if (rss_before is not None and rss_after is not None)
        else None
    )

    return McpSoakResult(
        startup_s=startup_s,
        orient_stats=compute_operation_stats(
            name="mcp_orient",
            samples_s=orient_samples,
            peak_rss_bytes=rss_after,
        ),
        context_stats=compute_operation_stats(
            name="mcp_context",
            samples_s=context_samples,
            peak_rss_bytes=rss_after,
        ),
        soak_calls=soak_calls,
        call_latencies_s=tuple(soak_latencies),
        rss_before_bytes=rss_before,
        rss_mid_bytes=rss_mid,
        rss_after_bytes=rss_after,
        rss_growth_bytes=rss_growth,
    )


def measure_mcp_soak(
    *,
    repo_dir: Path,
    soak_calls: int = 50,
    repeat: int = 5,
) -> McpSoakResult:
    """Run persistent MCP stdio server startup, latency, and soak RSS checkpoints."""
    return asyncio.run(
        _run_mcp_soak_async(repo_dir=repo_dir, soak_calls=soak_calls, repeat=repeat)
    )
