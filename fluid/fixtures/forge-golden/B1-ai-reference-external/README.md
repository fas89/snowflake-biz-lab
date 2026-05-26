# B1 Live AI Marker

This folder intentionally does not contain a `contract.fluid.yaml`.

B1 is no longer a replay/golden scenario. The active playbook calls
`task b1:forge:ai`, which uses Gemini/OpenAI at run time, writes the live
contract into the Path B workspace, and keeps the raw provider output under the
scenario runtime directory.

See [../README.md](../README.md) for the full refresh workflow.

## DMM publish without running the AI forge

If a demo (CI / no-LLM-tokens / offline) needs the **`silver.telco.subscriber360_ai_external_v1`**
product to exist in DMM so the C1 compose-CDP contract can resolve its
upstreams, run:

```bash
task path-b:seed-stubs       # publishes B1 + B2 stub silvers
# or in one shot:
task c1:demo:offline         # pre-* bronze + B1/B2 stubs + C1 forge-golden
```

`scripts/seed_path_b_stubs.py` synthesizes a minimal silver contract at this
exact ID (matching the exposeIds C1 consumes — `subscriber360_core`,
`subscriber_health_scorecard`) and publishes it via the new
`fluid publish --target datamesh-manager --auto-approve-access` path. The
stub is NOT a schema substitute — it carries placeholder columns just to
satisfy DMM's structural requirements. Real schemas live in the AI-forged
contract under `gitlab/path-b-ai-telco-silver-import-demo/variants/B1-...`.
