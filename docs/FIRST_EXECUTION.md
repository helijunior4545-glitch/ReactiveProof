# First testnet execution — Signal 150

## Provenance and scope

The local operator provided the CLI outputs for deployment recovery, exact creation-input checks, activation, the Signal receipt, contract-state queries and the successful three-receipt correlation on 2026-12-01/02 (local/UTC). The [trace report](evidence/first-signal-trace.json) transcribes the operator's actual final CLI JSON. It is not synthesized receipt data. The original operator-exported, sanitized [receipt snapshot](../studio/public_execution.json) was supplied and imported unchanged in content for V6.0. The workbench rechecks its correlation on every public evidence read. Independent RPC review and finality are not claimed.

## Deployment and activation

Wallet: `0x5dae99038d9bc99448a9f4f5478a88153833b3e7`. Each contract has the same address on its own chain: `0x1c489394b83eb251fcceb7c1c75290148d98239e` (first creation nonce on each independent EVM network).

| Contract | Chain | Creation transaction | Verified creation input bytes |
| --- | --- | --- | ---: |
| Origin | Base Sepolia (84532) | `0x3e9a04e1da5d867165bc1e845068e78e12e2c2a3416c6023fac7510e55c7f7c9` | 780 |
| Reactor | Reactive Lasna (5318007) | `0x0d1b751c7dfd1442a0b934a2ae785809215f3a2c5115133c8022c0f670287b9d` | 6658 |
| Destination | Unichain Sepolia (1301) | `0xfb5223cb76098e87257d5d5a7fe84a3242479c4aa833661f426cc63d16b8abcc` | 3591 |

Activation: `0xd75755d72c9059c51acf7ba7da19f3233505f385f6f7b9e4b16edd8aa3a4bf87` on Lasna; status 0x1, with Reactor activation and system-contract event. Operator reported exact creation inputs matched and wiring checks passed.

## Correlated execution

When: Signal from watched wallet. If: raw value >= 100. Then: record alert on Unichain Sepolia.

| Stage | Chain ID | Block | Transaction |
| --- | ---: | ---: | --- |
| Origin | 84532 | 66268388 | [0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e](https://sepolia.basescan.org/tx/0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e) |
| Reaction | 5318007 | 9738567 | `0x32b3462109de8c79aa59f239705f17ef389db8921e5fc21684e5dfaee37bdd75` |
| Destination | 1301 | 69323121 | [0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885](https://sepolia.uniscan.xyz/tx/0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885) |

Origin log index: 2. Event ID: `0x5fda43bed4245c47537281df295ef390c9053c636332c848e20130432427842c`. Raw amount: 150. Operator reported `processed(bytes32)=true`, `recorded(bytes32)=true`, `latestValue(address)=150`, and trace status matched with correlation_verified true.

Reactive explorer: https://lasna.reactscan.net/ (search for the reaction hash).

## Reproduce without signing

Use the public endpoints in omni/deployment.env.example, installed Foundry, and the local Django environment. Review all endpoint/chain identities. For example, fetch each receipt with `cast receipt HASH --rpc-url RPC --json`. To repeat the event search with the original local deployment evidence, use:

```bash
python manage.py trace_reactive_execution --settings=realmproof.settings_local \
 --cast-rpc --deployment-dir /absolute/deployment \
 --origin-receipt /absolute/deployment/signal-150.json \
 --log-index 2 --blocks 500 --windows 1 \
 --reaction-end 9738578 --destination-end 69323179 \
 --output /tmp/reactiveproof-first-trace.json \
 --snapshot /tmp/reactiveproof-first-snapshot.json
```

Export requires configured REACTIVE_ORIGIN_RPC, REACTIVE_OMNI_RPC and REACTIVE_DESTINATION_RPC. Paths must be new. No broadcast occurs. The matched trace is not a proof of consensus finality or continuous availability.

## CI

Commit `f40a069de503c8e416511cb9d149d8a6c0328ad6`: [CI 46790337800](https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46790337800), 34 Django tests + 23 Python script tests + 9 Solidity tests + 3 Chromium tests = 69 passed. [Studio source build](https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46790337829) succeeded. These are test results, distinct from the real chain execution above.
