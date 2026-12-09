# DeepRun Cloud Lab

Independent experimental MCP interoperability and bounded diagnostic server. Not intended for production.

## Run

After release 0.2.0 is published:

```sh
uvx yahcov-cloud-lab-mcp==0.2.0
```

Stdio transport. GitHub Actions builds and tests the distribution, publishes using PyPI Trusted Publishing, and verifies a fresh installation.

## Tools

- `ping()`: returns `DEEPRUN_CLOUD_OK`.
- `calculate(a, b)`: returns the sum.
- `get_runtime_info()`: visible CPU, affinity, observed cgroup limits, memory and temporary filesystem capacity; no host IDs.
- `benchmark_sha256()`: one fixed single-thread 16 MiB SHA-256 test, not a sustained CPU or LLM benchmark.
- `probe_egress()`: one HEAD request to fixed example.com HTTPS endpoint; no redirects or response contents.
- `probe_state()`: process-private temporary 32-byte marker and call counter. Does not demonstrate storage durability across restarts.

Diagnostics return JSON as text. Unknown or unreadable limits are null. Visible host resources and filesystem capacity are not necessarily allocated personal quotas.

No arbitrary shell commands, code execution, URLs, paths, credentials, private DeepRun data or local PC access are accepted. Only the tiny synthetic marker is written to temporary storage. Use within provider limits and only with authorized access.
