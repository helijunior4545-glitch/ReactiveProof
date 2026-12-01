# V2.0 preparation — protocol validation gates

Official documentation (reviewed December 1, 2026): https://dev.reactive.network/reactive-contracts and https://dev.reactive.network/callback-contracts.

The current hand-written interface matches the documented tuple field types and callback configuration shape. The reactor now ignores invalid log shape and unrelated logs rather than reverting. Official base-contract inheritance, wildcard value and payment ABI still need verification against pinned upstream source before deployment.

## Required live evidence

- Deploy origin, reactor and destination on supported testnets; verify chain IDs and destination proxy against official network table.
- Fund reactor and destination separately; check balances/reserves/debt.
- Activate the subscription; record activation receipt.
- Submit below-threshold signal; observe reaction without alert.
- Submit qualifying signal; record origin transaction, reactive transaction and destination receipt with matching event ID, user and value.
- Confirm destination state and proxy authentication. Never substitute a simulated receipt or manually invoked callback.
- Publish addresses, explorer links and transaction hashes only after verification.

No live evidence has been collected. Testnet balances and signer access are required; never commit private keys.
