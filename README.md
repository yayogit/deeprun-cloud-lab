# DeepRun Cloud Lab

Minimal experimental MCP interoperability proof of concept. Exposes only `ping` and `calculate` (addition). These tools do not access private files, credentials, local computers or external services.

## Run

After release 0.1.0 is published:

```sh
uvx yahcov-cloud-lab-mcp==0.1.0
```

The server uses stdio. Not intended for production. The workflow builds and tests the distribution, publishes using PyPI Trusted Publishing, and verifies a fresh installation.

## Tools

- `ping()`: returns `DEEPRUN_CLOUD_OK`.
- `calculate(a, b)`: returns the sum.
