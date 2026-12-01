"""Persistent MCP stdio server latency and soak RSS measurement (SPEC-018 R-2.2)."""

from __future__ import annotations

import asyncio
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from benchmarks.scale.hotpath import OperationStats, compute_operation_stats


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


def _extract_transport_pid(transport: StdioTransport) -> int | None:
    """Best-effort extraction of underlying stdio subprocess PID."""
    for attr in ("_process", "process", "_proc", "proc"):
        obj = getattr(transport, attr, None)
        if obj is not None and hasattr(obj, "pid"):
            pid = getattr(obj, "pid", None)
            if isinstance(pid, int):
                return pid
    return None


async def _run_mcp_soak_async(
    *,
    repo_dir: Path,
    soak_calls: int,
    repeat: int,
) -> McpSoakResult:
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "brain79", "--project-root", str(repo_dir)],
        cwd=str(repo_dir),
    )

    t_start = time.perf_counter()
    async with Client(transport) as client:
        startup_s = round(time.perf_counter() - t_start, 6)
        pid = _extract_transport_pid(transport)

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

        mixed_ops: tuple[tuple[str, dict[str, object]], ...] = (
            ("brain79_orient", {"task": "Inspect component"}),
            ("brain79_context", {"task": "Inspect telemetry"}),
            ("brain79_search", {"query": "telemetry"}),
            ("brain79_read_batch", {"paths": ["product/overview.md"]}),
            ("brain79_lint", {}),
        )

        for idx in range(soak_calls):
            tool_name, tool_args = mixed_ops[idx % len(mixed_ops)]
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
