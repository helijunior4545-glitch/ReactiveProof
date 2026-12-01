# V5.3-pre — Shared deployment and evidence pipeline

The existing deployment script now supports AUTOMATION_KIND=signal (default) and erc20_transfer. For Wallet Watch, export TOKEN_ADDRESS (an existing ERC-20 on Base Sepolia), WATCHED_USER, THRESHOLD (raw units), TRANSFER_DIRECTION=incoming or outgoing and AUTOMATION_KIND=erc20_transfer. Follow the funding, keystore and confirmation requirements in SMART_ALERT_FIRST_RUN.md. This deploys the reactor and destination, not a new token; the origin gas reserve is still required. Check token identity and semantics independently. No transfer of funds is initiated by the deployment script.

The same read-only wiring check verifies token, wallet, direction and threshold in transfer mode. To correlate receipts, use addresses.env from the deployment and the three transaction hashes. Export ORIGIN_LOG_INDEX as a decimal integer if the origin receipt contains multiple matching logs. The verifier checks direction, watched address, minimum value and the correlation identifier. It does not independently verify finality, contract bytecode or callback provenance.

Wallet Watch plans remain previews. Deployment requires a local funded testnet signer and explicit confirmation. No real transaction, live subscription, or callback has been executed or verified in this change. Browser activation and event monitoring remain future work.
