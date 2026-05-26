# Glossary

One page of definitions for the terms the launchpads and playbooks use.
If you are new to this repo, keep this tab open while reading
[Getting Started](getting-started.md).

## Core concepts

- **FLUID** — the data-product authoring and operations layer exposed by the
  `fluid` CLI. Every command (`fluid validate`, `fluid plan`, `fluid apply`,
  `fluid publish`, `fluid generate ci`, …) is part of the FLUID surface.
- **contract (`contract.fluid.yaml`)** — the source-of-truth YAML that
  declares a data product: its name, owner, exposes (output ports),
  consumes (input ports), schema, policies, builds, and schedule. Everything
  downstream is derived from it.
- **expose** — an output port of a data product: a named table/view/API that
  the product publishes. Each expose gets its own ODCS contract in DMM.
- **consume** — a declared dependency on another product's expose. `fluid
  publish --target datamesh-manager` turns product-to-product consumes into
  Entropy `Access` agreements, which are the DMM graph edges. These product
  consumes are not mirrored as DMM SourceSystems or ODPS input ports.
  Pass `--auto-approve-access` (or set `DMM_AUTO_APPROVE_ACCESS=true` —
  the local launchpad already does this) so the Access agreements land
  in `approved` status and DMM renders the lineage edge in the UI
  immediately. Without it, DMM keeps the agreements in `pending` status
  and the lineage graph for the published product looks empty until a
  human approves them through the DMM UI.
- **upstream pre-flight** — `fluid publish --target datamesh-manager`
  enumerates existing DataProduct IDs in DMM before PUTting any Access
  agreement. If a `consumes[].productId` references a product that has
  not been published yet, the agreement is SKIPPED with a structured
  `missing_upstream` warning rather than failing the whole publish with
  an opaque 404. Publish the upstream first (or use the offline stub
  flow described below for the C1 compose-CDP demo) to get the lineage
  edges to land.
- **forge-cli** — the source repository that builds `data-product-forge`
  (the pip package that ships `fluid`). Lives at
  `https://github.com/agentics-transformation/forge-cli`.

## Data-product specifications

Two distinct standards share the **ODPS** three-letter acronym in this lab.
Disambiguate by the publisher and by the version number:

- **ODCS** — Open Data Contract **Standard** v3.1.0 (Bitol.io). The
  schema-level contract shape that DMM stores per expose at
  `/api/datacontracts/{productId}.{exposeId}`.
  Emit via `fluid generate standard --format odcs`.
- **Bitol ODPS v1.0.0** *(center-stage default for `--format odps`)* — Bitol's
  Open Data Product **Standard** v1.0.0. `additionalProperties: false`;
  input/output ports carry `name` + `contractId` rather than `id` +
  `reference`. DMM uses this shape when `provider_hint=odps`.
  Emit via `fluid generate standard --format odps` (canonical) or
  `--format odps-bitol` (explicit alias).
- **LF/ODPI ODPS v4.1** *(opt-in via `--format odps-v4.1`)* — the Linux
  Foundation Open Data Product **Specification** v4.1, hosted by the Open
  Data Product **Initiative** (ODPI is the *organisation*; ODPS is the *spec
  name*). Single JSON document with `{schema, version, product}` shape.
  Emit via `fluid generate standard --format odps-v4.1`.
- **`--format opds`** — deprecated letter-swap alias of `--format odps-v4.1`.
  Still emits LF/ODPI ODPS v4.1 JSON but prints a WARNING. Avoid in new
  scripts and live demos; use `--format odps-v4.1` instead.
- **DPS** — the original "Data Product Specification" shape (pre-ODPS).
  Entropy Data treats DPS as legacy; this lab defaults to Bitol ODPS v1.0.0.

## Publishing & catalogs

- **DMM / Data Mesh Manager** — Entropy Data's catalog product. The local
  lab runs a Community Edition at `http://localhost:8095`. `fluid publish
  --target datamesh-manager` pushes the contract here.
- **Horizon** — a separate catalog target (not the default for this lab).
- **umbrella contract** — an ODCS contract `fluid publish` writes at
  `/api/datacontracts/{productId}` (no expose suffix) as a defensive resolution
  stub. The per-expose contracts at
  `/api/datacontracts/{productId}.{exposeId}` are what the schema actually
  lives in.
- **provider hint** — passed to DMM to select the data-product
  specification shape (`dps` vs `odps`). The lab defaults to `odps`.

## Pipeline lifecycle (11 stages)

`fluid generate ci --system jenkins` emits a pipeline that walks these
stages. Each `RUN_STAGE_N_*` toggle on the Jenkins job can skip one.

1. **bundle** — deterministic `.tgz` of the contract + MANIFEST.json
   (SHA-256 merkle root). Root of trust for every downstream stage.
2. **validate** — schema + SQL (sqlglot) + OpenAPI validators.
3. **generate artifacts** — ODCS + ODPS-Bitol + schedule + policies fanout.
4. **validate artifacts** — re-verify MANIFEST SHA-256 + per-format schemas.
5. **diff** — compare contract against live warehouse schema (drift gate).
6. **plan** — compute DDL operations; emits `bundleDigest` + `planDigest`.
7. **apply** — execute DDL. Modes: `dry-run`, `amend`, `create-only`,
   `amend-and-build`, `replace`, `replace-and-build`. The
   `amend-and-build` mode combines schema evolution with a dbt rebuild in
   one step (what the variant playbooks use).
8. **policy apply** — IAM / GRANT enforcement.
9. **verify** — post-apply reconciliation against the live warehouse
   (strict mode fails on any mismatch, including nullable↔required).
10. **publish** — push catalog artifacts (DMM / Horizon / …).
11. **schedule sync** — push generated DAGs to the scheduler (Airflow /
    MWAA / Composer / Astronomer / Prefect / Dagster).

## Scenarios in this lab

- **Pre-1 / Pre-2 / Pre-3** — three Source-Aligned Data Products (`telco_pre1_billing_dlt`,
  `telco_pre2_party_airbyte`, `telco_pre3_usage_meltano`) that ingest data
  from the `telco_source` Postgres database into the Snowflake bronze stage
  schema. Each uses a different acquisition engine (dlt / Airbyte / Meltano)
  wired through FLUID 0.7.3's `builds[].pattern: acquisition` block. They
  publish the same `bronze.telco.{billing,party,usage}_v1` product IDs the
  legacy passive Bronze contracts used to, so every silver variant
  continues to consume them unchanged.
- **Path A (ready-made)** — two silver variants derived from curated dbt
  assets:
  - **A1 external-reference** — references a dbt project sitting in
    `reference-assets/`.
  - **A2 internal-reference** — the same idea but the dbt project lives
    inside the workspace.
- **Path B (AI-forge)** — AI-authored silver variants:
  - **B1 ai-reference-external** — live-forged with Gemini or OpenAI from the
    seeded telco context, then hardened with stable lab guardrails so the
    external dbt/Jenkins/Airflow flow can run consistently.
  - **B2 ai-generate-in-workspace** — MCP-forged from the seeded Snowflake
    schema, then generated directly in the workspace.

## FLUID 0.7.3 vocabulary

- **acquisition build pattern** — `builds[].pattern: acquisition` declares a
  source-aligned ingestion pipeline. `fluid apply` (stage 7) invokes the
  matching forge-cli build runner under `fluid_build/build_runners/<engine>/`
  to move data from an external system into the contract's exposes. The
  pre-* scenarios in this lab all use this pattern.
- **acquisition engine** — one of `dlt`, `airbyte`, `meltano`, `duckdb`,
  `kafka-connect`, `debezium`. Each is implemented as a forge-cli runner
  with declared capabilities (`full_refresh`, `incremental_append`,
  `incremental_dedup`, `cdc`, `streaming`, `schema_discovery`, `dlp_scan`,
  `exactly_once`). Validation enforces `capabilities ⊆ runner.declared`.
- **schemaPolicy** — controls how the engine handles schema differences
  between source and target: `strict` (the contract is the source of truth;
  any drift fails), `discover_and_freeze` (engine discovers once, then
  locks), `evolve_safe` (additive changes allowed), `evolve_all` (anything
  goes). Pre-* contracts use `strict` so engines cannot mutate the
  FLUID-applied DDL.
- **SDP / ADP / CDP** — the Data Mesh data-product taxonomy added in 0.7.3:
  Source-Aligned (Bronze, e.g. pre-1/2/3), Aggregated (Silver, e.g. A1/A2/B1/B2),
  Consumption-Aligned (Gold, e.g. C1's customer_360_cdp). Set via
  `metadata.productType`; the validator infers the missing one when only
  `metadata.layer` is set.
- **C1 (compose-CDP)** — the gold-layer composition demo. Uses
  `fluid forge --from-product` to compose a Customer 360 CDP from the
  upstream B1 + B2 silver products, propagating PII tags and lineage
  through the composition. Produced by `task c1:demo` (chains
  `publish:pre → b1:forge → b2:forge → c1:forge → sync → build`) or
  per-stage via `task c1:forge` then Jenkins.
- **EngineRuntime registry** — the per-engine declarative facts table at
  `fluid_build/forge/core/pipeline_systems/_engine_specs.py` in forge-cli.
  Captures pip extras + runtime env vars (e.g. `AIRBYTE_PROJECT_DIR`,
  `AIRBYTE_TEMP_DIR`) + `needs_docker_socket` + operator-facing notes
  (e.g. `REQUIRES: /var/run/docker.sock`). Every CI emitter (jenkins,
  github_actions, gitlab_ci, circle_ci, azure_devops, bitbucket, tekton)
  consumes this registry so adding a new engine = one entry, not seven.

## Install tracks

- **demo-release** — installs the latest `data-product-forge` release
  from TestPyPI, resolved dynamically at bootstrap time. Use this when
  showing the demo in front of people.
- **dev-source** — installs `forge-cli` in editable mode from a local
  checkout (`pip install -e ../forge-cli`) so you can change FLUID
  behaviour and retest immediately. Use this when fixing forge-cli.

## Workspaces

- **Workspace A (`path-a-telco-silver-product-demo`)** — the synthetic
  GitLab demo repo under `gitlab/`, hosts A1 + A2 variants + their
  `Jenkinsfile` checked out by the Jenkins SCM pipelines.
- **Workspace B (`path-b-ai-telco-silver-import-demo`)** — the AI/MCP forge
  equivalent for B1 / B2 / C1. B1 + B2 are silver (subscriber360 from
  AI-forged dbt); C1 is the gold-layer compose-CDP demo that takes B1 + B2
  silver as inputs.

Both workspaces live under `./gitlab/` (gitignored) and are bootstrapped
from templates at `fluid/fixtures/workspaces/` via
`task workspaces:bootstrap`.
