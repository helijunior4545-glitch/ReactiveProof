# V5.9-pre — Testnet activation guide

Official references: https://dev.reactive.network/origins-and-destinations and https://dev.reactive.network/debugging . Review the current network and faucet requirements before sending. The buildathon requires deployed addresses and transaction hashes covering the full origin-to-callback loop: https://blog.reactive.network/reactive-omni-buildathon-thirty-days-to-find-out-what-one-second-buys/ .

1. Open /studio/, choose a template and enter actual public addresses. For the first run use Signal with a watched wallet you control. Preview and export the plan.
2. From the repository root run python3 omni/scripts/import_workflow.py /absolute/path/to/plan.json . This rebuilds an allowlisted public configuration, checks the supported graph and sends nothing.
3. Create or import a dedicated encrypted Foundry testnet keystore locally. Fund Base Sepolia ETH, Lasna REACT and Unichain Sepolia ETH. Never send or commit the private key or password.
4. Export the reviewed network parameters from omni/deployment.env.example, SIGNER_ADDRESS, KEYSTORE_ACCOUNT, REACTOR_FUND_WEI, DESTINATION_FUND_WEI, ORIGIN_GAS_RESERVE_WEI, OMNI_GAS_RESERVE_WEI, DESTINATION_GAS_RESERVE_WEI and a new absolute DEPLOYMENT_DIR. The workbench Manage drafts tab checks configured network identity, contract code and balances against operator-entered total budgets. These are not estimates.
5. After reviewing the plan and budgets, explicitly export CONFIRM_TESTNET_DEPLOY=YES and run python3 omni/scripts/import_workflow.py /absolute/path/to/plan.json --deploy . The local deployment pipeline checks chain IDs and funding, deploys contracts and checks wiring. Inspect any partial deployment before retrying.
6. With the Signal origin deployed, publish a qualifying event with the existing publish-signal.sh (see SMART_ALERT_FIRST_RUN.md). Identify the Omni reaction and destination callback in the explorers or the workbench bounded event search. Verify the three receipts with verify-smart-alert.sh or the guided trace console. Do not manually invoke the callback as evidence.
7. Record public addresses and transaction hashes and prepare the video. Do not label a preview, funding check or mocked receipt as a live run.

No funded signer is supplied, no transactions are broadcast by this version, and live execution has not been verified. Server read-only calls require configured RPCs and outbound HTTPS. No new dependencies or migrations.

## V5.9.3-pre — Local execution handoff
After successful deployment and publishing a qualifying origin event, configure REACTIVE_ORIGIN_RPC, REACTIVE_OMNI_RPC and REACTIVE_DESTINATION_RPC to the trusted endpoints. Use the generated addresses.env and saved origin receipt directly:

```bash
python manage.py trace_reactive_execution --settings=realmproof.settings_local \
  --deployment-dir /absolute/deployment \
  --origin-receipt /absolute/signal.json \
  --output /tmp/reactive-trace.json \
  --snapshot /tmp/reactive-public-run.json
```
The address file is parsed as data, not shell code; the origin receipt only identifies the transaction and event index. The server re-fetches it and looks up the matching reaction and callback within the latest 500 blocks on each network. Use --reaction-end and --destination-end to inspect older windows and --log-index for an ambiguous origin receipt. Each attempt requires a fresh output filename. Missing or ambiguous events produce a saved report and a nonzero exit; no snapshot is exported. Matched results optionally trigger a fresh RPC receipt export for review. No transaction, polling, auto-publication or funded execution occurs in this command. The operator must verify actual contract identity and callback provenance before publishing the snapshot.

## V5.9.3-pre.2 — Public network diagnostic
Run `python3 omni/scripts/testnet_probe.py --output /tmp/reactiveproof-testnet.json` with an unused filename. The independent Testnet Probe workflow performs the same read-only JSON-RPC queries on GitHub runners and retains a report even if a network check fails. It checks chain IDs, head block numbers and code at the documented Omni system and Unichain callback proxy addresses; only known public HTTPS endpoints are queried. It does not use a signer, estimate fees, send transactions or prove that a subscription/callback works. A zero-code infrastructure result is unconfirmed, not proof that the protocol is broken. RPC access from the GitHub runner does not imply access from the hosted Studio runtime. The next required action is to fund a dedicated local signer and follow the activation procedure above. Official network reference: https://dev.reactive.network/origins-and-destinations .

## V5.9.3-pre.3 — Base Sepolia read-only fallback
Run 46744551274 confirmed Lasna chain 5318007, head 9723359, system code 239 bytes; Unichain Sepolia chain 1301, head 69306569, proxy code 218 bytes. Base Sepolia returned HTTPError at eth_chainId, with no HTTP status captured by the old probe. Add https://base-sepolia-rpc.publicnode.com as an allowlisted diagnostic fallback for Base transport or response errors, preserving each attempt and HTTP status without remote payloads. Require chain 84532 and valid block number before accepting the alternate RPC. Wrong chain is never masked. All endpoints failing still exits nonzero. No automatic fallback for signing or broadcasting, no production RPC configuration change. The alternate endpoint has not yet been verified by the new run. Source: https://www.rpc-directory.com/chains/base/sepolia .

## V5.9.3-pre.4 — First-run local preparation
The actual public RPC diagnostic run [46744999534](https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46744999534) passed all three primary endpoints on 2026-12-01. No alternate endpoint was used. CI run 46744999560 passed 29 Django, 9 Solidity, 13 script and 3 browser tests. No deployment or callback was confirmed.

From the repository root, after creating a dedicated encrypted local testnet wallet, replace PUBLIC_ADDRESS with its public address:

```bash
python3 omni/scripts/prepare_first_run.py --signer PUBLIC_ADDRESS --output-dir "$HOME/reactiveproof-first-run"
```
This writes signal-plan.json (accepted by import_workflow.py) and readiness.json outside the repository. It reads only the public address and queries the chain-checked RPCs. Optionally supply all three --origin-budget-wei, --reaction-budget-wei and --destination-budget-wei parameters, using independently reviewed total budgets (operating funds plus gas). With no budget input, the tool reports balances only; a nonzero balance does not establish sufficient funding. Use a fresh directory for each attempt. A report is saved even for insufficient balances or RPC failures. No signer credential is requested and the script cannot deploy, fund or send transactions. Review the plan and use the existing explicit deployment procedure. Never automatically use a diagnostic fallback for signing.

## V5.9.3-pre.7 — Release handoff contract
Run 46748161537 passed 29 Django, 17 script, 9 Solidity and 3 Chromium tests; OCI build 46748161561 passed. Add an integration regression exercising actual Django preview JSON with the local importer executable for Signal, incoming and outgoing at both uint256 boundaries. The importer must reconstruct the public configuration, reject unsupported topology and never execute embedded configuration. Empty public evidence tests now use explicit empty fixtures rather than relying on the production manifest being empty, so publishing independently verified real evidence will not invalidate those tests. The actual manifest remains unpublished. No new functionality, migrations, funded signer or transaction. The release remains blocked on a real origin/reaction/callback trace.

## V5.9.3-pre.8 — Integration test decoder correction
Run 46748873940 passed Solidity, Chromium and OCI publication. The six interoperability subtests successfully imported the expected configuration, then raised TypeError because JSONDecoder.raw_decode returns an end offset, not the remaining text. Slice stdout at the returned offset and assert the exact validation-only message. Preserve all six scenarios and the invalid-chain rejection checks, which had not yet executed in the failing run. No production changes or skipped tests. Full CI remains required.
