# V5.0-pre — Testnet signal and receipt gates

Official references checked 2026-12-01:
- https://dev.reactive.network/origins-and-destinations — Base Sepolia 84532, Lasna 5318007, Unichain Sepolia 1301, destination proxy 0x775c9B990ADe401060B78D0e98684eEf8d2466C1.
- https://dev.reactive.network/reactive-contracts — opCode counts log topics; Signal has three topics.
- https://dev.reactive.network/reactscan — trace origin event through reaction and callback.

After following SMART_ALERT_FIRST_RUN.md and confirming the subscription, export ORIGIN_RPC, ORIGIN_ADDRESS, WATCHED_USER and KEYSTORE_ACCOUNT. Set SIGNAL_VALUE and SIGNAL_RECEIPT to an unused absolute path outside this repository. Explicitly set CONFIRM_TESTNET_SIGNAL=YES. Run bash omni/scripts/publish-signal.sh. Use a below-threshold signal (when threshold > 0) and a qualifying signal, with separate receipt files. An interrupted send must be inspected before retrying. Find the qualifying reaction and callback in Lasna Reactscan using the origin transaction hash; verify with verify-smart-alert.sh. A correlated receipt set is not independently authenticated finality or a deployment proof.

No actual funded signer, RPC calls, live transactions or callback delivery have been verified by this change. The new shell script is syntax-checked in CI, not exercised against a live wallet.
