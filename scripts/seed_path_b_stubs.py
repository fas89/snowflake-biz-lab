#!/usr/bin/env python3
"""Seed Path B silver stubs into DMM so the C1 compose-CDP demo renders lineage
without first running the LLM-driven `task b1:forge:ai` / `task b2:forge:mcp`.

Why this exists
---------------
The C1 forge-golden contract (``fluid/fixtures/forge-golden/C1-compose-cdp``)
consumes two silver products:

  * ``silver.telco.subscriber360_ai_external_v1`` (B1 — would be AI-forged
    via Gemini/OpenAI by ``task b1:forge:ai``)
  * ``silver.telco.subscriber360_ai_generated_v1`` (B2 — would be MCP-forged
    via ``task b2:forge:mcp``)

Neither silver exists on disk; both are generated at runtime in the lab's
canonical Path B flow. When a demo wants to land the full bronze→silver→gold
lineage graph in DMM **without** paying for LLM tokens (or when the demo
runs in CI / on a laptop without external API access), this script writes
deterministic stub silvers at the expected IDs and publishes them via
``fluid publish --target datamesh-manager``. C1 then publishes cleanly with
all 4 access agreements (2 ports each from B1 and B2) wired in.

The stubs are intentionally minimal — they satisfy DMM's structural
requirements (kind, apiVersion, owner team, output ports with the exposeIds
C1 consumes) and consume the three pre-* bronze products so the full graph
renders. They are NOT a substitute for the AI-forged contracts; the AI
versions carry the real schema and acquisition logic.

Usage
-----
    # From repo root, with `task launch` already done:
    python3 scripts/seed_path_b_stubs.py
    python3 scripts/seed_path_b_stubs.py --dry-run        # show contracts, don't publish
    python3 scripts/seed_path_b_stubs.py --no-auto-approve-access
    python3 scripts/seed_path_b_stubs.py --fluid-bin .venv.fluid-demo/bin/fluid
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from textwrap import dedent
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FLUID_BIN = str(REPO_ROOT / ".venv.fluid-dev" / "bin" / "fluid")

# Each stub is a (contractId, yaml_body) pair. The bodies mirror the shape
# the AI forge would produce just well enough to satisfy DMM:
#   - kind: DataProduct + apiVersion: v0.7.3 fluid contract
#   - owner team that the registrar auto-upserts on first publish
#   - the two exposeIds C1 consumes from each silver
#   - consumes[] pointing at the three pre-* bronze products so the
#     bronze → silver edges also land
STUBS: List[tuple[str, str]] = [
    (
        "silver.telco.subscriber360_ai_external_v1",
        dedent(
            """\
            fluidVersion: "0.7.3"
            id: silver.telco.subscriber360_ai_external_v1
            kind: DataProduct
            name: B1 Silver Subscriber 360 (AI external-reference stub)
            domain: telco

            description:
              purpose: |
                Stub silver product seeded by ``scripts/seed_path_b_stubs.py``
                so the C1 compose-CDP demo can land lineage edges without
                first running ``task b1:forge:ai``. The AI-forged version
                carries the real TM Forum schema; this stub only proves
                the wiring.

            metadata:
              layer: Silver
              productType: ADP
              status: draft
              owner:
                team: telco-customer-intelligence
                name: Customer Intelligence
                email: customer-intelligence@example.com

            exposes:
              - exposeId: subscriber360_core
                description: Subscriber 360 core entity view (party + account + service).
                binding:
                  platform: snowflake
                  location:
                    database: ANALYTICS
                    schema: SILVER
                    table: SUBSCRIBER360_CORE
                contract:
                  schema:
                    - name: party_id
                      type: string
                      required: true
                      tags: [primary-key, pii]
                    - name: subscriber_status
                      type: string
                    - name: ltv_score
                      type: decimal

              - exposeId: subscriber_health_scorecard
                description: Per-subscriber health scorecard (churn risk + engagement).
                binding:
                  platform: snowflake
                  location:
                    database: ANALYTICS
                    schema: SILVER
                    table: SUBSCRIBER_HEALTH_SCORECARD
                contract:
                  schema:
                    - name: party_id
                      type: string
                      required: true
                      tags: [primary-key]
                    - name: churn_risk
                      type: decimal
                    - name: engagement_score
                      type: decimal

            consumes:
              - productId: bronze.telco.party_v1
                exposeId: party_source
                purpose: party master data
              - productId: bronze.telco.usage_v1
                exposeId: usage_event_source
                purpose: telemetry events
            """
        ),
    ),
    (
        "silver.telco.subscriber360_ai_generated_v1",
        dedent(
            """\
            fluidVersion: "0.7.3"
            id: silver.telco.subscriber360_ai_generated_v1
            kind: DataProduct
            name: B2 Silver Subscriber 360 (AI in-workspace stub)
            domain: telco

            description:
              purpose: |
                Stub silver product seeded by ``scripts/seed_path_b_stubs.py``
                so the C1 compose-CDP demo can land lineage edges without
                first running ``task b2:forge:mcp``. The MCP-forged version
                carries the real schema reverse-engineered from Snowflake;
                this stub only proves the wiring.

            metadata:
              layer: Silver
              productType: ADP
              status: draft
              owner:
                team: telco-customer-intelligence
                name: Customer Intelligence
                email: customer-intelligence@example.com

            exposes:
              - exposeId: subscriber360_core
                description: Subscriber 360 core (B2 AI-generated variant).
                binding:
                  platform: snowflake
                  location:
                    database: ANALYTICS
                    schema: SILVER
                    table: SUBSCRIBER360_CORE_B2
                contract:
                  schema:
                    - name: party_id
                      type: string
                      required: true
                      tags: [primary-key, pii]
                    - name: subscriber_status
                      type: string

              - exposeId: subscriber_health_scorecard
                description: Subscriber health scorecard (B2 variant).
                binding:
                  platform: snowflake
                  location:
                    database: ANALYTICS
                    schema: SILVER
                    table: SUBSCRIBER_HEALTH_SCORECARD_B2
                contract:
                  schema:
                    - name: party_id
                      type: string
                      required: true
                      tags: [primary-key]
                    - name: ai_health_score
                      type: decimal

            consumes:
              - productId: bronze.telco.billing_v1
                exposeId: invoice_source
                purpose: billing signals
              - productId: bronze.telco.party_v1
                exposeId: party_source
                purpose: party master
            """
        ),
    ),
]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--fluid-bin",
        default=DEFAULT_FLUID_BIN,
        help=(
            "Path to the fluid CLI to invoke (default: %(default)s, the "
            "dev-source editable install)"
        ),
    )
    p.add_argument(
        "--target",
        default="datamesh-manager",
        help="Publish target (default: %(default)s)",
    )
    p.add_argument(
        "--no-auto-approve-access",
        action="store_true",
        help=(
            "Do NOT auto-approve the Access agreements generated from "
            "the stubs' consumes[]. DMM only renders lineage from "
            "APPROVED agreements, so omitting --auto-approve-access "
            "leaves the bronze→silver edges in 'pending' status and "
            "the lineage graph stays empty until you approve them."
        ),
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the stub contracts and the commands that would be run; do not publish.",
    )
    p.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Suppress publish output; only print pass/fail per stub.",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    fluid_bin = Path(args.fluid_bin)
    if not args.dry_run and not fluid_bin.exists():
        print(
            f"ERROR: fluid binary not found at {fluid_bin}.\n"
            "Run `task fluid:bootstrap:dev` (editable install) or pass "
            "--fluid-bin to override.",
            file=sys.stderr,
        )
        return 2

    if not args.dry_run and not os.environ.get("DMM_API_KEY"):
        print(
            "ERROR: DMM_API_KEY not set in env. Source the launchpad first:\n"
            "  source runtime/generated/launchpad.local.sh\n"
            "  source runtime/generated/fluid.local.env\n"
            "Or run `task launch` to bring up the stack from cold.",
            file=sys.stderr,
        )
        return 2

    failures = 0
    with tempfile.TemporaryDirectory(prefix="seed_path_b_stubs_") as td:
        for contract_id, body in STUBS:
            yaml_path = Path(td) / f"{contract_id}.fluid.yaml"
            yaml_path.write_text(body)
            cmd = [
                str(fluid_bin),
                "publish",
                str(yaml_path),
                "--target",
                args.target,
            ]
            if not args.no_auto_approve_access:
                cmd.append("--auto-approve-access")

            print(f"\n→ {contract_id}")
            if args.quiet:
                print(f"  ({' '.join(cmd)})")
            if args.dry_run:
                print(body.rstrip())
                continue

            result = subprocess.run(
                cmd,
                capture_output=args.quiet,
                text=True,
            )
            if result.returncode != 0:
                failures += 1
                print(f"  ✗ {contract_id} publish FAILED (exit {result.returncode})")
                if args.quiet and result.stderr:
                    print(result.stderr[-800:], file=sys.stderr)
            else:
                if args.quiet:
                    print(f"  ✓ {contract_id} published")

    if failures:
        print(f"\nFAILED: {failures} stub(s) did not publish cleanly.")
        return 1

    print(
        "\nDone. Path B silver stubs are now in DMM — `fluid publish` of the C1 "
        "compose-CDP contract will land all 4 silver → gold access edges."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
