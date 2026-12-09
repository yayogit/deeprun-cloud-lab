"""Smoke test of the installed distribution over MCP stdio."""
import asyncio
import hashlib
import json
import shutil
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(session, name, args=None):
    result = await session.call_tool(name, args or {})
    assert not result.isError, (name, result)
    texts = [getattr(item, "text", "") for item in result.content if item.type == "text"]
    assert texts, (name, result)
    return texts[0]


async def check():
    executable = shutil.which("yahcov-cloud-lab-mcp")
    assert executable, "Installed console entry point not found"
    with tempfile.TemporaryDirectory() as workdir:
        params = StdioServerParameters(command=executable, args=[], cwd=workdir)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "ping", "calculate", "get_runtime_info",
                    "benchmark_sha256", "probe_egress", "probe_state",
                }
                assert await call(session, "ping") == "DEEPRUN_CLOUD_OK"
                assert float(await call(session, "calculate", {"a": 2, "b": 3})) == 5
                info = json.loads(await call(session, "get_runtime_info"))
                assert info["version"] == "0.2.0"
                assert info["cpu_logical_visible"] >= 1
                assert info["temp_filesystem_total_bytes"] > 0
                assert 0 <= info["temp_filesystem_free_bytes"] <= info["temp_filesystem_total_bytes"]
                for key in ("cpu_quota_cores_observed", "memory_limit_bytes_observed"):
                    assert info[key] is None or info[key] > 0
                bench = json.loads(await call(session, "benchmark_sha256"))
                assert bench["bytes_hashed"] == 16 * 2**20
                assert bench["buffer_bytes"] == 256 * 1024
                assert bench["seconds"] > 0 and bench["mib_per_second"] > 0
                assert bench["sha256"] == hashlib.sha256(bytes(16 * 2**20)).hexdigest()
                first = json.loads(await call(session, "probe_state"))
                second = json.loads(await call(session, "probe_state"))
                assert first["write_read_ok"] and second["write_read_ok"]
                assert not first["same_marker_seen_before"] and second["same_marker_seen_before"]
                assert first["process_marker"] == second["process_marker"]
                assert first["call_count"] == 1 and second["call_count"] == 2
                assert second["marker_bytes"] == 32
                egress = json.loads(await call(session, "probe_egress"))
                assert egress["target"] == "https://example.com/"
                assert egress["seconds"] >= 0
                assert isinstance(egress["reachable"], bool)
                # Network denial is a valid diagnostic outcome.
                print("EGRESS_DIAGNOSTIC:", json.dumps(egress))
                print("MCP_SMOKE_PASS: 6 tools; 2 state calls; diagnostic version 0.2.0")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check(), timeout=45))
