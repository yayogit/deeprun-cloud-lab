"""Smoke test of the installed distribution over MCP stdio."""
import asyncio
import shutil
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check():
    executable = shutil.which("yahcov-cloud-lab-mcp")
    assert executable, "Installed console entry point not found"
    with tempfile.TemporaryDirectory() as workdir:
        params = StdioServerParameters(command=executable, args=[], cwd=workdir)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {"ping", "calculate"}
                ping = await session.call_tool("ping", {})
                assert not ping.isError, ping
                assert any(getattr(item, "text", "") == "DEEPRUN_CLOUD_OK" for item in ping.content), ping
                result = await session.call_tool("calculate", {"a": 2, "b": 3})
                assert not result.isError, result
                assert any(getattr(item, "text", "") in ("5", "5.0") for item in result.content), result
                print("MCP_SMOKE_PASS: ping=DEEPRUN_CLOUD_OK; calculate(2,3)=5")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check(), timeout=30))
