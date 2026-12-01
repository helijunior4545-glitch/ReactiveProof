# V2.3-pre — Smart Alerts deployment

Previous CI: https://github.com/helijunior4545-glitch/ReactiveProof/actions/runs/46708750527 (success).

Use a dedicated encrypted Foundry keystore (cast wallet import), never share or commit private keys. Export the public configuration in omni/deployment.env.example after checking current official testnet infrastructure. Set WATCHED_USER, THRESHOLD, REACTOR_FUND_WEI, DESTINATION_FUND_WEI, KEYSTORE_ACCOUNT and a new absolute DEPLOYMENT_DIR outside the repository. Verify the keystore corresponds to SIGNER_ADDRESS and fund all three testnets. Set CONFIRM_TESTNET_DEPLOY=YES only after reviewing the configuration.

Run bash omni/scripts/deploy-smart-alert.sh. The script deploys three contracts, records CLI outputs and activates the subscription. It is not a resumable deployment manager; if interrupted, inspect saved outputs and chain receipts before retrying. Do not rerun blindly. It does not prove callback delivery.

Next: publish a below-threshold signal and a qualifying signal from WATCHED_USER; collect origin, Omni and destination receipts and correlate Requested and AlertRecorded IDs. No manual callback counts as evidence.

The deployment script has not been executed against live networks. Foundry CLI output schema, RPC endpoints, operation code and sufficient funding remain live-validation gates.

## V5.1-pre safety gates

Before deployment, set ORIGIN_GAS_RESERVE_WEI, OMNI_GAS_RESERVE_WEI and DESTINATION_GAS_RESERVE_WEI to positive integer budgets derived from current estimates. The script checks balances against specified reserves plus contract operating funds; it does not guarantee actual gas costs. It now checks each creation receipt and records the three addresses after successful activation. Never retry an interrupted deployment blindly. Confirm signer ownership locally before running. No live wallet or funded deployment has been verified.
