"""Bounded diagnostics for the independent DeepRun Cloud Lab MCP."""
import hashlib
import json
import os
import platform
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("DeepRun Cloud Lab")
VERSION = "0.2.0"
_STATE_LOCK = threading.Lock()
_STATE_DIR = None
_STATE_ID = uuid.uuid4().hex
_STATE_CALLS = 0


def _text(path, limit=65536):
    try:
        with Path(path).open("r", encoding="utf-8", errors="replace") as f:
            return f.read(limit).strip()
    except OSError:
        return None


def _positive(text):
    try:
        value = int(text)
        return value if 0 < value < 2**60 else None
    except (TypeError, ValueError):
        return None


def _cgroup_paths(controller):
    """Consider readable root and nested cgroup limits; never expose paths."""
    root = Path("/sys/fs/cgroup")
    groups = []
    for line in (_text("/proc/self/cgroup") or "").splitlines():
        fields = line.split(":", 2)
        if len(fields) != 3:
            continue
        _, names, rel = fields
        if not names or controller in names.split(","):
            if ".." in Path(rel).parts:
                continue
            if not names:
                bases = [root]
            else:
                bases = [root / names, root / controller]
                if controller == "cpu":
                    bases += [root / "cpu,cpuacct", root / "cpuacct,cpu"]
            for base in bases:
                cursor = base / rel.lstrip("/")
                while True:
                    if cursor not in groups:
                        groups.append(cursor)
                    if cursor == base:
                        break
                    cursor = cursor.parent
    for base in (root, root / controller, root / "cpu,cpuacct", root / "cpuacct,cpu"):
        if base not in groups:
            groups.append(base)
    return groups


def _cpu_quota():
    values = []
    for directory in _cgroup_paths("cpu"):
        fields = (_text(directory / "cpu.max", 128) or "").split()
        if len(fields) == 2:
            quota, period = map(_positive, fields)
            if quota and period:
                values.append((quota / period, "cgroup_v2"))
        quota = _positive(_text(directory / "cpu.cfs_quota_us", 128))
        period = _positive(_text(directory / "cpu.cfs_period_us", 128))
        if quota and period:
            values.append((quota / period, "cgroup_v1"))
    return min(values, default=(None, None), key=lambda x: x[0])


def _memory_limit():
    values = []
    for directory in _cgroup_paths("memory"):
        for filename, source in (
            ("memory.max", "cgroup_v2"),
            ("memory.limit_in_bytes", "cgroup_v1"),
        ):
            limit = _positive(_text(directory / filename, 128))
            if limit:
                values.append((limit, source))
    return min(values, default=(None, None), key=lambda x: x[0])


def _visible_memory():
    try:
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, OSError, ValueError):
        return None


def _cpu_model():
    for line in (_text("/proc/cpuinfo") or "").splitlines():
        if line.startswith("model name") and ":" in line:
            return line.split(":", 1)[1].strip()[:160]
    return None


@mcp.tool()
def ping() -> str:
    """Check remote execution availability."""
    return "DEEPRUN_CLOUD_OK"


@mcp.tool()
def calculate(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b


@mcp.tool()
def get_runtime_info() -> str:
    """Report CPU, memory, and temporary filesystem limits visible to this process, without host identifiers."""
    quota, cpu_source = _cpu_quota()
    mem_limit, mem_source = _memory_limit()
    try:
        affinity = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        affinity = None
    disk = shutil.disk_usage(tempfile.gettempdir())
    return json.dumps({
        "version": VERSION,
        "system": platform.system(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "cpu_model": _cpu_model(),
        "cpu_logical_visible": os.cpu_count(),
        "cpu_affinity_count": affinity,
        "cpu_quota_cores_observed": quota,
        "cpu_quota_source": cpu_source,
        "memory_visible_bytes": _visible_memory(),
        "memory_limit_bytes_observed": mem_limit,
        "memory_limit_source": mem_source,
        "temp_filesystem_total_bytes": disk.total,
        "temp_filesystem_free_bytes": disk.free,
        "note": "Observed limits only; null means unknown. Filesystem capacity is not a personal quota.",
    })


@mcp.tool()
def benchmark_sha256() -> str:
    """Run one fixed-size single-thread SHA-256 benchmark (16 MiB, 256 KiB buffer)."""
    block = b"\x00" * (256 * 1024)
    rounds = 64
    start = time.perf_counter()
    digest = hashlib.sha256()
    for _ in range(rounds):
        digest.update(block)
    seconds = max(time.perf_counter() - start, 1e-9)
    size = len(block) * rounds
    return json.dumps({
        "bytes_hashed": size,
        "buffer_bytes": len(block),
        "seconds": seconds,
        "mib_per_second": (size / 2**20) / seconds,
        "sha256": digest.hexdigest(),
        "note": "One bounded hash workload, not an LLM or sustained CPU benchmark.",
    })


@mcp.tool()
def probe_egress() -> str:
    """Attempt a HEAD request to the fixed public HTTPS example.com endpoint; no redirects or response content."""
    start = time.perf_counter()
    result = {"target": "https://example.com/", "http_status": None, "reachable": False, "error_type": None}
    try:
        with httpx.Client(timeout=3.0, follow_redirects=False) as client:
            response = client.head(result["target"])
            result["http_status"] = response.status_code
            result["reachable"] = 200 <= response.status_code < 400
    except httpx.HTTPError as exc:
        result["error_type"] = type(exc).__name__
    result["seconds"] = round(time.perf_counter() - start, 3)
    return json.dumps(result)


@mcp.tool()
def probe_state() -> str:
    """Check a tiny process-private temporary marker across calls. No user data or user-specified paths."""
    global _STATE_DIR, _STATE_CALLS
    with _STATE_LOCK:
        _STATE_CALLS += 1
        if _STATE_DIR is None:
            _STATE_DIR = tempfile.TemporaryDirectory(prefix="cloud-lab-")
        marker = Path(_STATE_DIR.name) / "marker"
        previous = _text(marker, 64)
        marker.write_text(_STATE_ID, encoding="ascii")
        return json.dumps({
            "process_marker": _STATE_ID,
            "call_count": _STATE_CALLS,
            "same_marker_seen_before": previous == _STATE_ID,
            "write_read_ok": _text(marker, 64) == _STATE_ID,
            "marker_bytes": 32,
            "note": "Process-private temporary storage only; not evidence of durable storage after restart.",
        })


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
