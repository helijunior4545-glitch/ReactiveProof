# V2.2 — Read-only deployment preflight

CI run 46707144051: 5 Solidity tests and 2 Django tests passed. No live deployment yet.

1. Confirm official Omni chain IDs, RPCs, system and callback proxy addresses, exact ABI, wildcard constants, callback sender identity and payment mechanism. Do not use legacy Lasna values without confirmation.
2. Export public configuration from omni/deployment.env.example in a local shell; never commit RPC credentials or signer secrets.
3. Run bash omni/scripts/preflight.sh. It checks chain IDs, public signer balances, contract bytecode and local tests. Bytecode presence does not establish ABI compatibility; system precompiles may require a different official check.
4. Only after protocol verification, use a dedicated funded testnet signer via an encrypted keystore. Deploy origin, reactor, destination, then activate subscription. Confirm each receipt before proceeding.
5. Publish below-threshold and qualifying signals; independently retrieve origin, reaction and destination receipts and correlate the emitted identifiers. Record chain IDs, addresses, transaction hashes, receipt status and event data. No manual callback or simulated evidence qualifies.

Blockers: official ABI verification and funded signer. No transactions are broadcast by this phase.
