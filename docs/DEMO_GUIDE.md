# V6.1 — Judge-facing demonstration

The hosted workbench V6.0 was reported displaying all three matched transaction hashes, event ID and amount 150 without login. V6.1 brings the archived execution summary to the landing and workbench, moves the receipt evidence before generic explorer links, and provides direct origin/destination explorer links and a Reactscan lookup. The snapshot, Solidity contracts, funding and signer are unchanged. No browser signing, automatic deployment, live RPC or finality claim is added.

Suggested demo: open the landing, select Explore execution evidence, show the three receipts and common event ID, then use Build & preview to configure a new draft. Explain that drafts are simulations until separately deployed with a local funded signer. The public receipt snapshot is archived evidence, not live monitoring. Verify the V6.1 CI and hosted redeployment before recording.
