# ReactiveProof Omni core (V1.0 prototype)

New Solidity implementation, separate from imported RealmProof. A user publishes a numeric signal; an Omni subscription watches that user's events and requests a destination alert when the threshold is met. The destination records an authenticated alert without moving user funds.

Proposed networks: Base Sepolia (84532), Reactive Lasna (5318007), Unichain Sepolia (1301). Unichain Sepolia proxy: 0x775c9B990ADe401060B78D0e98684eEf8d2466C1 (verify against official documentation before deployment).

Deploy Origin, deploy Reactor on Lasna, deploy Destination with the official proxy and Reactor address, fund both payer contracts, activate the Reactor and only then publish a signal. Use official Omni documentation to verify ABI, wildcard semantics and payer settlement before live deployment.

Local tests: cd omni && forge test -vv. Tests use a mock system contract and simulated proxy identity; they do not prove network delivery. No compilation, deployment, or live receipts have been verified yet. The initial alert is a primitive, not a complete no-code automation product. See https://dev.reactive.network/reactive-contracts and https://dev.reactive.network/callback-contracts.
