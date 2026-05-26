# B2 MCP Marker

This folder intentionally does not contain a `contract.fluid.yaml` or generated
asset tree.

B2 is now generated at run time by `task b2:forge:mcp`. That command starts the
forge-cli MCP server, reads the lab's seeded Snowflake schema, writes the raw
MCP model under the scenario runtime directory, and generates the B2 dbt,
Airflow, and Jenkins assets inside the Path B workspace.

See [../README.md](../README.md) for the full refresh workflow.

## DMM publish without running the MCP forge

If a demo (CI / no-LLM-tokens / offline) needs the
**`silver.telco.subscriber360_ai_generated_v1`** product to exist in DMM so the
C1 compose-CDP contract can resolve its upstreams, run:

```bash
task path-b:seed-stubs       # publishes B1 + B2 stub silvers
# or in one shot:
task c1:demo:offline         # pre-* bronze + B1/B2 stubs + C1 forge-golden
```

`scripts/seed_path_b_stubs.py` synthesizes a minimal silver contract at this
exact ID (matching the exposeIds C1 consumes — `subscriber360_core`,
`subscriber_health_scorecard`) and publishes it via the new
`fluid publish --target datamesh-manager --auto-approve-access` path. The
stub is NOT a substitute for the MCP-reverse-engineered schema; it carries
placeholder columns just to satisfy DMM's structural requirements. Real
schemas live in the MCP-forged contract under
`gitlab/path-b-ai-telco-silver-import-demo/variants/B2-...`.
