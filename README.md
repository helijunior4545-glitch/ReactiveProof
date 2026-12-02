# ReactiveProof

Independent visual event-driven automation tooling for Reactive Omni. New product prototype, not affiliated with Reactive Network.

The landing links to one unified workbench at /studio/: templates, visual rule previews, session drafts, operator event discovery, cross-chain receipt correlation and deployment readiness. The first funded cross-chain Signal run has been reported successful by the local operator, with all three transaction receipts correlated. See [first execution evidence](docs/FIRST_EXECUTION.md) and the [operator trace report](docs/evidence/first-signal-trace.json). The public workbench snapshot remains unpublished until the actual exported receipt file is imported. The new Solidity core is in [omni/](omni/README.md). Imported RealmProof components remain in the repository for provenance and potential dependency reuse, but the former public Gno product routes are not exposed by the new URL configuration. See [provenance](docs/REACTIVEPROOF_PROVENANCE.md).

## Local preview

Install requirements in a virtual environment, then run:

```sh
python manage.py runserver --settings=realmproof.settings_local
```

Open http://127.0.0.1:8000/. The preview runs locally in the browser. Tests: `python manage.py test studio.test_reactive_ui --settings=realmproof.settings_local`. Solidity tests: `cd omni && forge test`.

See [activation guide](docs/ACTIVATION_GUIDE.md) and [public execution evidence](docs/PUBLIC_EXECUTION.md). CI tests exercise local contracts and mocked RPCs. The operator's funded deployment and correlated callback trace are documented below; independent receipt review, public snapshot publication and eligibility clarification remain separate gates. MIT license.

## First testnet execution

Signal 150 met threshold 100 and was recorded on Unichain Sepolia. The operator's CLI reported `correlation_verified: true`, `processed(eventId): true`, `recorded(eventId): true` and destination value 150.

| Stage | Chain ID | Transaction |
| --- | ---: | --- |
| Origin | 84532 | [0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e](https://sepolia.basescan.org/tx/0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e) |
| Reaction | 5318007 | `0x32b3462109de8c79aa59f239705f17ef389db8921e5fc21684e5dfaee37bdd75` ([Reactscan](https://lasna.reactscan.net/)) |
| Callback | 1301 | [0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885](https://sepolia.uniscan.xyz/tx/0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885) |

All three deployments use address `0x1c489394b83eb251fcceb7c1c75290148d98239e` on their respective chains. [Full evidence and reproduction steps](docs/FIRST_EXECUTION.md). This is the operator-reported trace, not a replacement for the exported raw receipt snapshot or an independent finality attestation.
