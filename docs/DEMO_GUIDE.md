# V6.1 — Judge-facing demonstration

The hosted workbench V6.0 was reported displaying all three matched transaction hashes, event ID and amount 150 without login. V6.1 brings the archived execution summary to the landing and workbench, moves the receipt evidence before generic explorer links, and provides direct origin/destination explorer links and a Reactscan lookup. The snapshot, Solidity contracts, funding and signer are unchanged. No browser signing, automatic deployment, live RPC or finality claim is added.

Suggested demo: open the landing, select Explore execution evidence, show the three receipts and common event ID, then use Build & preview to configure a new draft. Explain that drafts are simulations until separately deployed with a local funded signer. The public receipt snapshot is archived evidence, not live monitoring. Verify the V6.1 CI and hosted redeployment before recording.

## V6.2 — From public evidence to an editable rule

In Verify execution, click Load proven rule. The guest builder loads the archived Signal wallet, threshold 100 and sample 150 into a new unsaved simulation, without making RPC calls or signing. Existing draft edits require confirmation before replacement. Run preview to evaluate the threshold and optionally export a new deployment plan. The exported plan remains live=false, not_deployed, with no transaction hashes; it does not replay or activate the original run. To deploy your own automation, replace the demonstration wallet with your own public address and follow the local signer guide. The receipt snapshot is unchanged. The archived-rule shortcut is limited to Signal snapshots; ERC-20 reconstruction is not exposed in this version.

## V6.3 — Guided local deployment handoff

After previewing or saving a valid workflow, Prepare deployment opens the Manage drafts panel with the exact validated public parameters and a download of the same JSON used by the builder. Editing or reloading a draft invalidates the in-memory handoff until another successful validation; the handoff is not a persistent deployment status. Review the watched wallet and token, replace example addresses, and validate the downloaded file locally using the existing import_workflow.py command before following ACTIVATION_GUIDE.md. A valid graph does not establish funding, ownership, deployment or activation. There is no new signing or broadcast path. The original Signal execution evidence and Solidity contracts remain unchanged.

## V6.4 — Guided trace recovery

The staff-only Verify execution trace now explains each stage status and distinguishes missing block-window events, RPC errors, reverted receipts, ambiguous matches, threshold misses and correlation mismatches. When the downstream searches are successful or return no events, Prepare earlier block windows moves missing stages backwards by one bounded window while keeping a found receipt's original window pinned. Genesis is not wrapped; ambiguous or failed queries require review. The button only prepares the inputs and clears the old report: the operator explicitly runs another read-only search. No retry transaction, auto-polling, signing, deployment or contract change. The public demo snapshot stays unchanged. Local historical searches remain available through trace_reactive_execution --cast-rpc --windows.

## V6.5 — Portable public execution evidence

Verify execution offers a Markdown technical report and a sanitized JSON receipt archive, generated from the same validated published snapshot. The report includes chain IDs, contracts, blocks, transaction hashes, threshold, matched raw amount, event ID and SHA-256 of the deterministic downloaded archive. The checksum is for file consistency, not authenticity or consensus finality. Both endpoints are public GET downloads, fail closed for missing/corrupt evidence, and perform no RPC queries. Preview exports remain separate. No new transaction, dependency, migration or contract change. The original snapshot file is unchanged.
