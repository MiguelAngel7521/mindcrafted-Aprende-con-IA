"""Real-provider gate: several independent campaigns planned, judged and published by a live model.

    python -m mindcrafted.generator.real_gate --runs 3

It is the only command allowed to announce a verified AI campaign. Without a credential
it stops as BLOCKED_EXTERNAL before any request; scripted providers can never approve.
Exit codes: 0 at least one campaign approved, 1 none approved, 3 blocked by the environment.
"""

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time

from . import api
from .agent_provider import ProviderConfig, RealProvider
from .agent_publication import PublicationAuthority
from .agent_tools import Budgets
from .ai_planner import CampaignPlanner
from .provider_response import GenerationError, ProviderError

ROOT = Path(__file__).resolve().parents[2]
MATERIALS = (ROOT / "mindcrafted/demo/apuntes.md", ROOT / "tests/fixtures/material/apuntes.md")
APPROVED, REJECTED, BLOCKED, TEST_ONLY = "APPROVED", "REJECTED", "BLOCKED_EXTERNAL", "TEST_ONLY"


def configured_provider(structured_mode="strict"):
    """The configured real provider, or the reason why there is none. Never returns a secret."""
    try:
        name, url = api.provider_config()
        api._get_client()  # Resolves the credential exactly like a real request, without sending one.
        return RealProvider(ProviderConfig(name, api._get_default_model(), url, structured_mode)), None
    except (ProviderError, ValueError) as error:
        return None, str(error)


def failure(error):
    """A category for the report. Provider text and model output stay out of it."""
    if isinstance(error, (ProviderError, GenerationError)):
        return error.category
    if isinstance(error, TimeoutError):
        return "TIMEOUT"
    head = str(error).split(":")[0].split("/")[0].strip()
    return head if head and head.replace("_", "").isalnum() and head.isupper() else type(error).__name__


async def one_campaign(source, provider, output, budgets):
    """One independent generation. Every gate belongs to the application, not to the model."""
    started, events = time.monotonic(), []
    collector = api._provider_events_ctx.set(events)
    planner = CampaignPlanner(source, provider, budgets=budgets)
    row = {"status": REJECTED, "failure": None, "sourceHash": hashlib.sha256(source.encode()).hexdigest(),
           "authority": None, "regions": 0, "mechanics": [], "judge": None}
    try:
        package = await planner.run()
        final = planner.final_session
        quality = package["regionQuality"][-1]
        row.update(regions=len(package["campaign"]["regions"]), authority=quality["judgeAuthority"], judge=quality["judge"],
                   mechanics=[p["archetype"] for r in package["campaign"]["regions"] for p in r["world"]["puzzles"]],
                   campaignHash=package["config"]["worldHash"])
        await PublicationAuthority(output, allow_real=True).publish(final)
        real = type(provider) is RealProvider and quality["judgeAuthority"] == "REAL_JUDGE" and quality["approved"] is True
        row["status"] = APPROVED if real else TEST_ONLY
    except (ValueError, TypeError, KeyError, TimeoutError, GenerationError, ProviderError) as error:
        row["failure"] = failure(error)
    finally:
        api._provider_events_ctx.reset(collector)
    usage = [event.get("usage") or {} for event in events]
    row.update(seconds=round(time.monotonic() - started, 1), calls=sum(e["tool"] == "provider" for e in planner.audit),
               repairs=max((s.repairs for s in planner.sessions), default=0),
               rejectedSteps=dict(Counter(e["errorCategory"] for e in planner.audit if e.get("errorCategory"))),
               tokens={key: sum(int(u.get(key) or 0) for u in usage) for key in ("prompt_tokens", "completion_tokens", "total_tokens")})
    return row, planner.audit


async def run_gate(sources, provider, output, *, runs=3, budgets=None):
    if not 1 <= runs <= 20:
        raise ValueError("El número de campañas debe estar entre 1 y 20")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    budgets = budgets or Budgets(max_tool_calls=100, max_repairs=3, total_timeout=1800)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    rows = []
    for number in range(runs):
        row, audit = await one_campaign(sources[number % len(sources)], provider, output / f"{stamp}-campaign-{number + 1}", budgets)
        (output / f"{stamp}-audit-{number + 1}.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        rows.append(row)
        print(f"Campaña {number + 1} de {runs}: {row['status']}" + (f" ({row['failure']})" if row["failure"] else ""), flush=True)
    approved = [row for row in rows if row["status"] == APPROVED]
    status = APPROVED if approved else TEST_ONLY if rows and all(row["status"] == TEST_ONLY for row in rows) else REJECTED
    report = {"status": status, "createdAt": stamp, "provider": provider.config.provider, "model": provider.config.model,
              "structuredMode": provider.config.structured_mode, "runs": rows,
              "metrics": {"planned": runs, "approved": len(approved), "approvalRate": round(len(approved) / runs, 3),
                          "distinctCampaigns": len({row.get("campaignHash") for row in approved}),
                          "averageRepairs": round(sum(row["repairs"] for row in rows) / runs, 2),
                          "averageSeconds": round(sum(row["seconds"] for row in rows) / runs, 1),
                          "totalTokens": sum(row["tokens"]["total_tokens"] for row in rows),
                          "failures": dict(Counter(row["failure"] for row in rows if row["failure"]))}}
    write_report(output, report)
    return report


def write_report(output, report):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "real-gate.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv=None):
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--source", type=Path, action="append", help="Apuntes en texto o Markdown; se puede repetir")
    parser.add_argument("--output", type=Path, default=Path("output/real-gate"))
    parser.add_argument("--structured-mode", choices=["strict", "best_effort", "json_mode"], default="strict")
    args = parser.parse_args(argv)
    provider, reason = configured_provider(args.structured_mode)
    if provider is None:
        write_report(args.output, {"status": BLOCKED, "reason": reason, "runs": []})
        print(f"FIRST VERIFIED AI CAMPAIGN: {BLOCKED}\nFalta una credencial de proveedor. Copia .env.example como .env, añade tu clave y repite este comando.")
        return 3
    sources = [path.read_text(encoding="utf-8") for path in (args.source or MATERIALS)]
    report = asyncio.run(run_gate(sources, provider, args.output, runs=args.runs))
    print(json.dumps(report["metrics"], ensure_ascii=False))
    print("FIRST VERIFIED AI CAMPAIGN: " + ("APPROVED" if report["status"] == APPROVED else "NOT APPROVED"))
    return 0 if report["status"] == APPROVED else 1


if __name__ == "__main__":
    sys.exit(main())
