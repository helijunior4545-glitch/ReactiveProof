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

## V7.5 — Two-minute judge walkthrough (target, not measured)

1. Open the landing page. The default example compares 150 raw units with a threshold of 100.
2. Move the threshold to 300. Observe that the expected callback becomes "No callback".
3. Click Continue in workbench. The same values load into a fictional Signal workflow and a server-validated preview runs automatically.
4. Inspect preview, then export the simulation JSON if desired. Change the threshold to 100 and run another preview.
5. Select Verify execution. Review the archived outcome, three correlated receipts and recorded value 150. Expand receipt details and the common event identifier. External explorers allow separate review.
6. Download the receipt archive and execution report; compare the SHA-256 checksum against the downloaded bytes.

No account, funded signer, wallet extension or live RPC is required for this guest journey. The simulation is not a replay or live transaction. The published snapshot is operator-exported evidence, not an independent finality attestation.

Automated acceptance tests cover the continuous journey at desktop (1440×900) and mobile (390×844), assert the same input values, distinguish simulation exports from archived evidence, check checksum consistency, verify no saved draft or operator UI appears, and require only same-origin requests with two workflow preview POSTs. Run with:

```sh
python manage.py test studio.test_reactive_browser.WorkbenchBrowserTests.test_judge_journey_desktop studio.test_reactive_browser.WorkbenchBrowserTests.test_judge_journey_mobile --settings=realmproof.settings_browser_test -v 2
```

Hosted deployment inspection and real human usability timing remain separate checks.

## V7.6 — Hosted release verification

After redeploying the source artifact, run the manual GitHub Actions workflow **Hosted guest acceptance**. It checks the fixed public HTTPS deployment for release 7.6, actual guest interaction, mobile and desktop layout, archived evidence, download checksum and absence of guest operator controls. It never signs or broadcasts a transaction; its only POST is a simulation preview. Screenshots are saved as workflow artifacts even on failure where available. The check is deliberately manual because source publication does not guarantee redeployment. A green local CI is not evidence that the hosted release is current.
