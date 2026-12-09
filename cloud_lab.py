from mcp.server.fastmcp import FastMCP

mcp = FastMCP("DeepRun Cloud Lab")

@mcp.tool()
def ping() -> str:
    """Check remote execution availability."""
    return "DEEPRUN_CLOUD_OK"

@mcp.tool()
def calculate(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b

def main():
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()
