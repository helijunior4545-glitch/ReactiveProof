"""Read-only advice for a completed trace lookup; never authorize a retry transaction."""
ADVICE = {
    "not_configured": "Configure the operator RPC for this network before retrying the lookup.",
    "rpc_error": "Check RPC availability, chain ID and provider limits. No execution failure can be inferred.",
    "not_found": "The receipt was not returned. Verify the transaction hash and network; do not resend it.",
    "reverted": "This receipt reports a reverted transaction. Inspect its cause before considering any new transaction.",
    "event_mismatch": "Review the origin emitter, event signature, wallet and log index.",
    "not_found_in_window": "No matching event in this block range. Search an earlier range or check a newer head if delivery is pending.",
    "ambiguous": "Multiple matching events were returned. Narrow the range and inspect the individual receipts.",
    "success": "A successful receipt was found; correlation with the other stages is checked separately.",
    "not_checked": "Resolve the preceding stage before interpreting this result.",
}
STAGES = ("origin", "reaction", "destination")


def recovery_guidance(report):
    stages = {s["stage"]: s for s in report["stages"]}
    guidance = []
    for name in STAGES:
        status = stages.get(name, {}).get("status", "not_checked")
        guidance.append({"stage": name, "message": ADVICE.get(status, "Review the receipt and configured parameters.")})
    overall = {
        "matched": "All three receipts correlate. Export and review the evidence; no new transaction is needed.",
        "below_threshold": "The origin amount did not meet the configured threshold. No callback is expected for this rule.",
        "mismatch": "Receipts were found but correlation failed. Review event IDs, wallet, amount and contract addresses.",
        "incomplete": "The trace is incomplete, not proof that automation failed. Continue with read-only checks.",
    }.get(report["status"], "Review the trace before taking action.")
    previous = None
    downstream = [stages.get(name, {}) for name in STAGES[1:]]
    if report["status"] == "incomplete" and all(s.get("status") in ("success", "not_found_in_window") for s in downstream):
        # Preserve a successful stage's exact window while moving missing stages backwards.
        # Never wrap around genesis or silently skip a failed/ambiguous query.
        if any(s["status"] == "not_found_in_window" and s.get("next_end_block") is not None for s in downstream):
            candidate = {}
            for name, stage in zip(STAGES[1:], downstream):
                end = stage.get("next_end_block") if stage["status"] == "not_found_in_window" else None
                end = stage.get("to_block") if end is None else end
                if not isinstance(end, str) or not end.isascii() or not end.isdecimal() or len(end)>20 or int(end)>=2**64:
                    break
                candidate[name+"_end"] = end
            if len(candidate) == 2:
                previous = candidate
    return {"summary": overall, "stages": guidance, "previous_windows": previous}
