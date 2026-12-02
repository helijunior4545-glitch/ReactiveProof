# ReactiveProof

**Visual cross-chain automation for Reactive Omni — set it, automate it, verify it.**

[![Watch the ReactiveProof hackathon demo](https://img.youtube.com/vi/2QoptyhmCeA/hqdefault.jpg)](https://youtu.be/2QoptyhmCeA)

**[Watch the demo video (YouTube)](https://youtu.be/2QoptyhmCeA)** · [Live demo](https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br/) · [Open workbench](https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br/studio/) · [Inspect execution evidence](https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br/studio/#verify)

[![ReactiveProof CI](https://github.com/helijunior4545-glitch/ReactiveProof/actions/workflows/reactive-ci.yml/badge.svg?branch=main)](https://github.com/helijunior4545-glitch/ReactiveProof/actions/workflows/reactive-ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Reactive Omni Buildathon 2026 · Set It and Forget It**

Independent prototype; not affiliated with Reactive Network.

## What problem does it solve?

Creating an event-driven cross-chain automation usually requires understanding contract deployment, event subscriptions, callback authentication and transaction tracing. ReactiveProof brings these steps into a visual workbench, so users can configure a rule, preview its behavior, prepare deployment and inspect execution evidence without writing new contract code for each rule.

## Judge quick start

No account, wallet connection or testnet funds are required to explore the guest demonstration.

1. Open the [workbench](https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br/studio/).
2. Select a Signal template and configure a public watched address, threshold 100 and sample 150.
3. Preview the matching result; change the threshold to 300 to see a blocked result. These are simulations, not transactions.
4. Open [Verify execution](https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br/studio/#verify) to inspect the previously recorded three-chain Signal execution.
5. Export the technical report or sanitized receipt archive and inspect the shared event identity.
6. Optionally open Deployment to explore wallet connection, network selection and the validated plan handoff.

See the [demo walkthrough](docs/DEMO_GUIDE.md) and [submission kit](docs/SUBMISSION_KIT.md). The recorded demo does not claim a new funded browser execution.

## How it works

```mermaid
flowchart LR
    A["Base Sepolia: Origin Signal"] --> B["Reactive Lasna: Reactor"]
    B --> C{"Threshold met?"}
    C -->|Yes| D["Unichain Sepolia: authenticated callback"]
    C -->|No| E["No qualifying alert"]
    D --> F["Recorded alert and execution evidence"]
```

The Signal contract emits an event. The Reactive contract evaluates the configured watched wallet and threshold and requests a destination callback for qualifying events. The destination contract authenticates the callback and records the alert. ReactiveProof provides the visual configuration, simulation and receipt-correlation layer around this process.

| Capability | Scope |
| --- | --- |
| Visual builder | Signal, incoming ERC-20 and outgoing ERC-20 rules; templates, session drafts, comparisons and validated plan export |
| Wallet integration | Optional EIP-1193 connection, explicit network switching and balance checks |
| Browser deployment | Experimental Signal-only creation, recovery journal, wiring checks, activation and qualifying origin Signal submission |
| Execution evidence | Public archived Signal receipt correlation, Markdown report and sanitized JSON archive with SHA-256 checksum |
| Local operator tools | Funded CLI deployment, activation, RPC event discovery and cross-chain trace correlation |

## First funded testnet execution

The local operator reported a successful Signal execution with raw amount **150**, threshold **100**, and a recorded destination value of **150**. The CLI reported `correlation_verified: true`, `processed(eventId): true` and `recorded(eventId): true`.

### Contract deployments

All three contracts use address `0x1c489394b83eb251fcceb7c1c75290148d98239e` on their respective independent chains.

| Contract | Network / chain ID | Creation transaction |
| --- | --- | --- |
| Origin | Base Sepolia / 84532 | [0x3e9a04e1da5d867165bc1e845068e78e12e2c2a3416c6023fac7510e55c7f7c9](https://sepolia.basescan.org/tx/0x3e9a04e1da5d867165bc1e845068e78e12e2c2a3416c6023fac7510e55c7f7c9) |
| Reactor | Reactive Lasna / 5318007 | `0x0d1b751c7dfd1442a0b934a2ae785809215f3a2c5115133c8022c0f670287b9d` |
| Destination | Unichain Sepolia / 1301 | [0xfb5223cb76098e87257d5d5a7fe84a3242479c4aa833661f426cc63d16b8abcc](https://sepolia.uniscan.xyz/tx/0xfb5223cb76098e87257d5d5a7fe84a3242479c4aa833661f426cc63d16b8abcc) |

Lasna activation transaction: `0xd75755d72c9059c51acf7ba7da19f3233505f385f6f7b9e4b16edd8aa3a4bf87`.

### Full execution cycle

| Stage | Block | Transaction |
| --- | ---: | --- |
| Origin | 66268388 | [0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e](https://sepolia.basescan.org/tx/0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e) |
| Reaction | 9738567 | `0x32b3462109de8c79aa59f239705f17ef389db8921e5fc21684e5dfaee37bdd75` ([Reactscan](https://lasna.reactscan.net/)) |
| Callback | 69323121 | [0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885](https://sepolia.uniscan.xyz/tx/0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885) |

Event ID: `0x5fda43bed4245c47537281df295ef390c9053c636332c848e20130432427842c` (origin log index 2).

**Evidence scope:** this is the operator-reported funded CLI execution, not a newly funded browser execution. The public workbench re-correlates the operator-exported receipt snapshot without live RPC. Independent RPC verification and consensus finality are not claimed.

- [Full execution evidence and reproduction steps](docs/FIRST_EXECUTION.md)
- [Operator trace report](docs/evidence/first-signal-trace.json)
- [Published receipt snapshot](studio/public_execution.json)

## Release and quality

**V9.5.3 — experimental Signal execution candidate.** The implementation adds a separately signed qualifying Signal and a verified origin event handoff after the browser creation, recovery, wiring and activation steps. Guest cross-chain RPC discovery is not enabled; operator access and configured RPCs are required for live trace discovery.

The V9.5.3 source commit [`6bba8bb`](https://github.com/helijunior4545-glitch/ReactiveProof/commit/6bba8bb1cc9755b0ea0c69d81911410cb6386ebc) passed **161 automated tests**, confirmed from the CI logs:

| Suite | Passed |
| --- | ---: |
| Django | 55 |
| Chromium | 29 |
| Python CLI | 23 |
| Solidity | 9 |
| JavaScript / compiled ABI | 11 |
| Browser deployment logic / mocked RPC | 34 |
| **Total** | **161** |

[CI results](https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46912778922) · [Studio source publication](https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46912779069)

Tests are not a security audit or proof of live browser execution. The hosted demo may run a different revision; confirm its release marker before presenting newer capabilities. V8.6 (`a134a9b`) remains the earlier validated hackathon baseline.

## Wallet and safety

Guest previews, drafts, plan export and public evidence require no wallet. Real transactions require a funded testnet signer and explicit user approval. The server does not hold private keys. The browser journal stores public deployment data locally; it is not independent proof or cross-device recovery. Ambiguous submissions must not be automatically retried. Fee estimates may omit additional L1 fees. ERC-20 rules are supported in previews and contract tests, but funded ERC-20 execution and browser ERC-20 deployment are not claimed.

## Run locally

Install the Python requirements in a virtual environment, then start the Django workbench:

```sh
python -m pip install -r requirements.txt
python manage.py migrate --settings=realmproof.settings_local
python manage.py runserver --settings=realmproof.settings_local
```

Open http://127.0.0.1:8000/.

```sh
python manage.py test studio.test_reactive_ui studio.test_reactive_rules studio.test_reactive_accounts --settings=realmproof.settings_local
cd omni
bash scripts/install-omni-lib.sh
forge test
```

See [CI workflow](.github/workflows/reactive-ci.yml) for the complete test setup and [Omni contracts](omni/README.md) for Solidity tooling. Browser deployment artifacts are generated at source publication.

## Documentation

| Guide | Purpose |
| --- | --- |
| [Submission kit](docs/SUBMISSION_KIT.md) | Contest description, links and remaining gates |
| [Browser deployment](docs/BROWSER_DEPLOYMENT.md) | Release-by-release capabilities and limitations |
| [Activation guide](docs/ACTIVATION_GUIDE.md) | Funded local deployment and activation |
| [Public execution](docs/PUBLIC_EXECUTION.md) | Archived evidence and verification |
| [Release acceptance](docs/RELEASE_ACCEPTANCE.md) | Reproducible checks and release gates |
| [Provenance](docs/REACTIVEPROOF_PROVENANCE.md) | Prior infrastructure and new contest work |

## Architecture, Provenance and License

ReactiveProof and RealmProof are independent products developed by the same author, sharing a reusable software infrastructure.

ReactiveProof introduces a dedicated cross-chain automation architecture, including Reactive Omni smart contracts, visual rule configuration, deployment workflows, authenticated callbacks, and execution verification.

This approach accelerates development while maintaining distinct product objectives and implementations.

For implementation history, reused components, and eligibility clarification status, see the [technical provenance documentation](docs/REACTIVEPROOF_PROVENANCE.md).

Released under the [MIT License](LICENSE), retaining the original copyright notice.
