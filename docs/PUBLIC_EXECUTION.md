# Public execution evidence
The public workbench Verify execution tab renders the repository-controlled studio/public_execution.json snapshot. The initial file intentionally has a null execution. Public GET requests never query RPCs and never accept arbitrary evidence. The exporter re-fetches successful receipts from the three chain-checked HTTPS RPCs, checks the selected log, wallet, amount and matching event ID, and writes a new local file only if correlation succeeds. Use a configured local Django environment with REACTIVE_ORIGIN_RPC, REACTIVE_OMNI_RPC, REACTIVE_DESTINATION_RPC set to trusted endpoints.
Example command (replace every placeholder with actual public values):
```bash
python manage.py export_reactive_evidence --settings=realmproof.settings_local \
 --kind signal --origin ORIGIN_TX --reaction REACTION_TX --destination CALLBACK_TX \
 --origin-contract ORIGIN_ADDRESS --reaction-contract REACTOR_ADDRESS \
 --destination-contract DESTINATION_ADDRESS --wallet WATCHED_USER \
 --minimum 100 --log-index 0 --output /tmp/reactiveproof-public-run.json
```
Review the resulting snapshot, verify the deployed contracts and callback provenance independently, then explicitly copy the file to studio/public_execution.json and commit it for publication. Do not use test fixtures or manually invoked callbacks. Public rendering rechecks correlation within archived receipt data; a repository-controlled snapshot is not a live RPC attestation, finality proof or proof of bytecode identity. No private key, RPC URL or password is included. No real run has been exported or published by V5.9.1. No migration or new dependency.

## V5.9.3-pre.14 — local read-only Cast transport

The operator reported a successful Signal 150, processed(eventId)=true and recorded(eventId)=true, and latestValue=150 on the destination. The Python HTTP trace failed on the origin RPC; a three-receipt snapshot remains unpublished. The trace command accepts --cast-rpc to use the working Foundry transport for its read-only chain/receipt/log methods, including the nested snapshot export. The web application continues using bounded HTTPS requests, now with an explicit user agent and an eight-second timeout. Use bounded search windows and review the actual receipt snapshot before publication. No live receipt hashes are fabricated.

## V5.9.3-pre.15 — bounded historical trace recovery

The Cast transport successfully re-fetched the real origin receipt. The first search found no matching downstream events in the latest 500-block windows, although the operator reported both processed and recorded state true. Use --windows 1..20 and --reaction-end / --destination-end to search older non-overlapping windows independently on each downstream network, stopping at the first nonempty window per stage. Each request still covers at most 500 blocks. The report records total searched bounds, window count and next earlier block. This is not exhaustive beyond the searched range and cannot establish global uniqueness. HTTP discovery remains single-window. Export still requires correlation of all three receipts.

## First real execution — operator trace matched

See [FIRST_EXECUTION.md](FIRST_EXECUTION.md) and the [reported CLI trace](evidence/first-signal-trace.json). The local operator successfully exported the actual snapshot after correlating all three receipts. At this historical stage the repository-controlled receipt snapshot remained null until the original exported file was provided and reviewed.

## V6.0 — published first execution snapshot

The operator supplied the original sanitized export from the matched local trace, now stored in [studio/public_execution.json](../studio/public_execution.json). No missing logs were reconstructed. All three receipt hashes, blocks, watched wallet, event ID, raw value 150 and threshold 100 match the operator trace. The public API and workbench revalidate archived event correlation and do not query live RPC. A regression test covers the actual published manifest, not only synthetic fixtures. The public deployment must be refreshed separately; no new transactions were sent and no consensus finality is claimed.
