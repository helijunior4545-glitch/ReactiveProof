# V2.3-pre — Smart Alerts deployment

Previous CI: https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46708750527 (success).

Use a dedicated encrypted Foundry keystore (cast wallet import), never share or commit private keys. Export the public configuration in omni/deployment.env.example after checking current official testnet infrastructure. Set WATCHED_USER, THRESHOLD, REACTOR_FUND_WEI, DESTINATION_FUND_WEI, KEYSTORE_ACCOUNT and a new absolute DEPLOYMENT_DIR outside the repository. Verify the keystore corresponds to SIGNER_ADDRESS and fund all three testnets. Set CONFIRM_TESTNET_DEPLOY=YES only after reviewing the configuration.

Run bash omni/scripts/deploy-smart-alert.sh. The script deploys three contracts, records CLI outputs and activates the subscription. It is not a resumable deployment manager; if interrupted, inspect saved outputs and chain receipts before retrying. Do not rerun blindly. It does not prove callback delivery.

Next: publish a below-threshold signal and a qualifying signal from WATCHED_USER; collect origin, Omni and destination receipts and correlate Requested and AlertRecorded IDs. No manual callback counts as evidence.

The deployment script has not been executed against live networks. Foundry CLI output schema, RPC endpoints, operation code and sufficient funding remain live-validation gates.

## V5.1-pre safety gates

Before deployment, set ORIGIN_GAS_RESERVE_WEI, OMNI_GAS_RESERVE_WEI and DESTINATION_GAS_RESERVE_WEI to positive integer budgets derived from current estimates. The script checks balances against specified reserves plus contract operating funds; it does not guarantee actual gas costs. It now checks each creation receipt and records the three addresses after successful activation. Never retry an interrupted deployment blindly. Confirm signer ownership locally before running. No live wallet or funded deployment has been verified.

## V5.1.1 — wiring checks and operator handoff

The deployment shell now inherits errexit inside command substitutions to stop on failed creation or receipt checks. check-wiring.sh compares deployed getters and chain IDs through read-only RPC calls. Run it separately with the exported configuration and addresses.env after deployment. Mocked RPC regression tests exercise valid wiring and mismatches; they do not establish live network connectivity.

For funding, use dedicated testnet accounts only: Base Sepolia ETH (https://www.alchemy.com/faucets/base-sepolia), Unichain Sepolia ETH (https://developers.uniswap.org/docs/unichain/tools/faucets), and Lasna REACT (https://dev.reactive.network/debugging#testnet-react-not-received). Check current faucet requirements and budgets. Do not commit keys, keystore passwords, or private RPC credentials. No live deployment is claimed.

## V5.9.3-pre.9 — Foundry CLI compatibility

First funded operator attempt stopped at argument parsing: Foundry 1.10.1 rejected `--sender` for `forge create`. Use `--from` and the encrypted `--account` instead. Check CLI flags and decrypt/compare the signer before making any broadcast. CI checks the installed CLI help and guards against the invalid flag. Inspect the failed evidence directory and pending/latest nonces before using a new output directory. The failed attempt does not establish a live deployment or callback.

## V5.9.3-pre.10 — Recover a mined Origin

For a Signal run interrupted after the first creation only, set RESUME_ORIGIN_DIR to the absolute directory containing origin.json and origin.receipt.json, and DEPLOYMENT_DIR to a new absolute directory. The recovery guard requires origin nonce 1, both other chain nonces 0 (latest and pending), no nonempty later artifacts, matching saved and freshly fetched successful creation receipts, and identical on-chain Origin runtime bytecode. It copies the Origin evidence into the new directory and skips redeployment. Any mismatch stops before broadcasting. This is deliberately not general resumption; later interruptions require manual review. No callback is claimed.

## V5.9.3-pre.12 — recover three creations before activation

If all three creation JSON files exist but activation was not sent, use `bash omni/scripts/resume-activation.sh /absolute/previous-dir` with the public Signal configuration exported. This is read-only and verifies current receipts, chain IDs, nonces (1 latest and pending on all networks), runtime presence, exact compiled creation calldata and constructor arguments, and wiring with an unset recipient. For an explicitly confirmed activation, set `KEYSTORE_ACCOUNT`, `OMNI_GAS_RESERVE_WEI`, a new `DEPLOYMENT_DIR`, and `CONFIRM_TESTNET_ACTIVATE=YES`, and append `--activate`. It estimates activation and copies evidence before sending only the activation transaction. If anything fails, inspect evidence and nonces; do not retry blindly. It does not prove callback delivery or subscription health.

## V5.9.3-pre.13 — canonical creation input diagnostics

The first three-contract recovery passed fresh receipts, nonces, code presence and pre-activation wiring, but the creation calldata comparison failed without identifying the stage. Fetch the canonical JSON-RPC `eth_getTransactionByHash` object directly, require its hash/from/to/input fields, compare exact local creation code plus ABI constructor args, and print stage, lengths, first differing byte, constructor suffix match and SHA-256 digests for each mismatch. Check all three stages and fail closed before any activation. No comparison is waived; the actual cause remains unconfirmed until a live diagnostic run.
