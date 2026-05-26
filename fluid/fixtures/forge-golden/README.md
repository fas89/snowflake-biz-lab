# Forge Golden Fixtures

This folder holds markers for scenarios that used to rely on deterministic replay copies. B1 and B2 intentionally have no replay contracts here; B1 calls `task b1:forge:ai`, and B2 calls `task b2:forge:mcp`.

## Why this exists

`fluid forge` delegates to an upstream LLM that this repo cannot fully seed or pin. On a live demo, the same spoken prompt can produce different build IDs, different column names, or a subtly different contract shape. Any shape change can break the downstream `validate -> plan -> apply -> generate ci` chain.

The active B1 and B2 paths solve that differently: they preserve raw provider/MCP output and then apply lab guardrails for runnable Snowflake/dbt flows.

This is also called out in the [FLUID Gap Register](../../../docs/fluid-gap-register.md) under "AI `forge` for Snowflake + dbt silver aggregation". Once forge-cli can emit the exact B1 operational envelope directly, this folder can shrink to an evergreen fallback.

## Structure

```
fluid/fixtures/forge-golden/
  B1-ai-reference-external/
    README.md             # marker: B1 intentionally has no replay contract
  B2-ai-generate-in-workspace/
    README.md             # marker: B2 intentionally has no replay contract
  C1-compose-cdp/
    contract.fluid.yaml   # deterministic compose contract; references the
                          # B1/B2 silver IDs that the AI/MCP forges would
                          # have produced at run time
```

Do not add B1 or B2 golden contracts. The active playbooks intentionally run
their provider-backed generation steps.

## Active B1 Path

For the active B1 flow, use `task b1:forge:ai`; for B2, use `task b2:forge:mcp`.

## Publishing C1 to DMM without running the AI forges

The C1 contract here is deterministic — it can be published as-is — but its
`consumes[]` references the **B1 and B2 AI-forged** silver product IDs
(`silver.telco.subscriber360_ai_external_v1` and
`silver.telco.subscriber360_ai_generated_v1`). Those silvers normally land in
DMM as side-effects of `task b1:forge:ai` + `task b2:forge:mcp` + the per-track
publish steps. If you skip the AI forges, those silvers are missing from DMM
and the C1 publish lands the product but **drops every Access agreement**
(forge-cli's pre-flight upstream check skips them with a `missing_upstream`
warning — no 404 noise, but no lineage edges either).

Two ways to get the full bronze → silver → gold lineage in DMM:

1. **Real AI flow** (production-grade):
   `task publish:pre && task b1:forge:ai && task b2:forge:mcp && task c1:forge`
   then publish via `task c1:demo` (or the equivalent ``fluid publish ...``).
   The AI-forged silver contracts carry real TM-Forum-aligned schemas.

2. **Offline stub flow** (CI / no-LLM-tokens demos):
   `task c1:demo:offline` — publishes the three pre-* bronze contracts, then
   `task path-b:seed-stubs` (synthesizes minimal silver products at the AI
   IDs and publishes them via `fluid publish --target datamesh-manager
   --auto-approve-access`), then publishes the C1 forge-golden contract.
   Drops the same 6 products + 8 lineage edges into DMM in under 10 seconds
   without any external API call. Stubs are intentionally minimal — they
   prove wiring, not schema correctness.
