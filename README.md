# ReactiveProof — V9.5.3 experimental Signal execution

V8.3.1 corrects the compact editor geometry by consolidating duplicate headings and placing setup controls in one desktop row. The original geometry acceptance threshold is unchanged.

Independent visual event-driven automation tooling for Reactive Omni. New product prototype, not affiliated with Reactive Network.

The landing includes a local, interactive threshold simulation requiring no account or wallet. Continue in workbench carries the selected bounded demo amounts into a fictional Signal configuration and runs a server-validated preview without saving a draft or sending a transaction. Saved workflows can be imported and compared against a session baseline. The [demo guide](docs/DEMO_GUIDE.md) explains how to inspect the public execution and load its archived Signal parameters as a new simulation, then prepare a validated local deployment handoff. The landing links to one unified workbench at /studio/: templates, visual rule previews, session drafts, operator event discovery, cross-chain receipt correlation and deployment readiness. The first funded cross-chain Signal run has been reported successful by the local operator, with all three transaction receipts correlated. See [first execution evidence](docs/FIRST_EXECUTION.md) and the [operator trace report](docs/evidence/first-signal-trace.json). The operator-exported receipt snapshot is published in [studio/public_execution.json](studio/public_execution.json) and re-correlated by the public workbench without requiring sign-in or live RPC. Verify execution also exports a portable Markdown report and a sanitized receipt archive with a matching SHA-256 checksum. The new Solidity core is in [omni/](omni/README.md). Imported RealmProof components remain in the repository for provenance and potential dependency reuse, but the former public Gno product routes are not exposed by the new URL configuration. See [provenance](docs/REACTIVEPROOF_PROVENANCE.md).

## Release status

V8.6 (commit a134a9b) remains the validated hackathon baseline. V9.1 adds optional browser wallet readiness, not transaction signing. V9.2 compiles the four creation artifacts at publication and includes an offline transaction preparation module. V9.3.2 adds explicit sequential browser signing for the three Signal creation transactions. V9.4 saves a public deployment journal and requires receipt rechecks after reload. V9.5.1 adds read-only pre-activation wiring checks against the original plan. V9.5.2 adds separately reviewed activation on Lasna with a persistent submission marker and receipt checks. V9.5.3 adds a separately signed qualifying Signal and verified origin event handoff. V9.5.3 is a release candidate, not a production security certification or a confirmed contest submission. See [release acceptance gates](docs/RELEASE_ACCEPTANCE.md) for the reproducible checks and remaining external requirements.

## Wallet requirements

No wallet connection or login is needed for guest previews, session drafts, plan export or public archived evidence. Browser wallet readiness can inspect the selected account and native balance on each supported testnet after explicit connection and network selection. Balance checks alone do not establish sufficient funding. Experimental browser Signal deployment requests three individually reviewed creation transactions through the user's wallet. Creation receipt checks are not wiring or activation verification. The CLI remains the complete activation path. The server never holds private keys. The supported ERC-20 alert rules have local tests; the documented funded execution is the Signal example.

[Public demo](https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br/) · [Submission kit](docs/SUBMISSION_KIT.md)

## Judge quick start

Try the landing sliders, continue into the workbench, inspect the automatic preview, change the threshold, and select Verify execution to inspect the three archived receipts. Download the technical report and receipt archive to verify file consistency. No login or wallet required. See the [judge walkthrough and acceptance tests](docs/DEMO_GUIDE.md#v75--two-minute-judge-walkthrough-target-not-measured).

## Local preview

Install requirements in a virtual environment, then run:

```sh
python manage.py runserver --settings=realmproof.settings_local
```

Open http://127.0.0.1:8000/. The preview runs locally in the browser. Tests: `python manage.py test studio.test_reactive_ui --settings=realmproof.settings_local`. Solidity tests: `cd omni && forge test`.

See [activation guide](docs/ACTIVATION_GUIDE.md) and [public execution evidence](docs/PUBLIC_EXECUTION.md). CI tests exercise local contracts and mocked RPCs. The operator's funded deployment and correlated callback trace are documented below; Independent RPC review, hosted redeployment and eligibility clarification remain separate gates. MIT license.

## First testnet execution

Signal 150 met threshold 100 and was recorded on Unichain Sepolia. The operator's CLI reported `correlation_verified: true`, `processed(eventId): true`, `recorded(eventId): true` and destination value 150.

| Stage | Chain ID | Transaction |
| --- | ---: | --- |
| Origin | 84532 | [0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e](https://sepolia.basescan.org/tx/0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e) |
| Reaction | 5318007 | `0x32b3462109de8c79aa59f239705f17ef389db8921e5fc21684e5dfaee37bdd75` ([Reactscan](https://lasna.reactscan.net/)) |
| Callback | 1301 | [0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885](https://sepolia.uniscan.xyz/tx/0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885) |

All three deployments use address `0x1c489394b83eb251fcceb7c1c75290148d98239e` on their respective chains. [Full evidence and reproduction steps](docs/FIRST_EXECUTION.md). The [published receipt snapshot](studio/public_execution.json) is the operator-exported evidence with relevant logs, not an independent finality attestation.
