"""Portable evidence from the curated public snapshot, never from request input."""
import hashlib
import json
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET
from .reactive_public_evidence import (
    SCHEMA, STAGES, clean_plan, snapshot_receipt, summarize, read_manifest,
)

NETWORK_NAMES = {"origin": "Base Sepolia", "reaction": "Reactive Lasna", "destination": "Unichain Sepolia"}


def export_bundle(manifest):
    result = summarize(manifest)
    if result["execution"] is None:
        return None
    # Rebuild only the approved public fields. Never export arbitrary extra
    # manifest metadata, credentials or unrelated logs.
    plan = clean_plan(manifest["execution"]["plan"])
    receipts = {
        stage: snapshot_receipt(manifest["execution"]["receipts"][stage], plan, stage)
        for stage in STAGES
    }
    public_plan = dict(plan, minimum=str(plan["minimum"]), log_index=str(plan["log_index"]))
    snapshot = {"schema": SCHEMA, "execution": {"plan": public_plan, "receipts": receipts}}
    summary = summarize(snapshot)["execution"]
    archive = (json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    digest = hashlib.sha256(archive).hexdigest()
    lines = [
        "# ReactiveProof — Testnet execution report",
        "",
        "**Evidence type:** Operator-published archived receipts",
        "",
        "**Correlation:** 3/3 receipts matched",
        "",
        "This report describes the published execution, not a workflow preview or a new transaction.",
        "",
        "## Automation",
        "",
        f"- Trigger: {summary['kind']}",
        f"- Watched wallet: `{summary['wallet']}`",
        f"- Minimum raw amount: {summary['minimum_raw']}",
        f"- Matched raw amount: {summary['value_raw']}",
        f"- Origin log index: {summary['origin_log_index']}",
        "- Destination action: Record alert",
        f"- Event ID: `{summary['event_id']}`",
        "",
        "## Correlated transactions",
        "",
        "| Stage | Network | Chain ID | Block | Contract | Transaction |",
        "|---|---|---:|---:|---|---|",
    ]
    for stage in summary["stages"]:
        name = stage["stage"]
        tx = stage["transaction"]
        link = {
            "origin": f"[{tx}](https://sepolia.basescan.org/tx/{tx})",
            "reaction": f"`{tx}` ([Reactscan](https://lasna.reactscan.net/))",
            "destination": f"[{tx}](https://sepolia.uniscan.xyz/tx/{tx})",
        }[name]
        lines.append(f"| {name} | {NETWORK_NAMES[name]} | {stage['chain_id']} | {stage['block']} | `{stage['contract']}` | {link} |")
    lines.extend([
        "",
        "## Reproduce and inspect",
        "",
        "Download the accompanying reactiveproof-receipts.json archive from Verify execution.",
        f"SHA-256 of the downloaded archive: `{digest}`",
        "",
        "The checksum checks file consistency only. It is not a digital signature or independent attestation.",
        "",
        "Source and reproduction guide: https://github.com/helijunior4545-glitch/ReactiveProof/blob/main/docs/FIRST_EXECUTION.md",
        "",
        "## Verification scope",
        "",
        summary["limitation"],
        "No live RPC query or transaction is performed by this export. Simulation plans are not execution evidence.",
        "",
    ])
    return archive, "\n".join(lines).encode("utf-8")


def download(kind):
    try:
        bundle = export_bundle(read_manifest())
    except (OSError, ValueError, TypeError, KeyError, OverflowError, AttributeError):
        return JsonResponse({"status": "unavailable", "error": "Published evidence could not be validated."}, status=503)
    if bundle is None:
        return JsonResponse({"status": "not_published", "error": "No execution evidence published."}, status=404)
    archive, report = bundle
    content, mime, filename = (
        (archive, "application/json", "reactiveproof-receipts.json")
        if kind == "archive" else (report, "text/markdown; charset=utf-8", "reactiveproof-execution-report.md")
    )
    response = HttpResponse(content, content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def receipt_archive(request):
    return download("archive")


@require_GET
def execution_report(request):
    return download("report")
