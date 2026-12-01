#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for tool in forge cast; do command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }; done
: "${ORIGIN_RPC:?Set origin testnet RPC}"
: "${OMNI_RPC:?Set Omni testnet RPC}"
: "${DESTINATION_RPC:?Set destination testnet RPC}"
: "${ORIGIN_CHAIN_ID:?Set verified origin chain ID}"
: "${OMNI_CHAIN_ID:?Set verified Omni chain ID}"
: "${DESTINATION_CHAIN_ID:?Set verified destination chain ID}"
: "${OMNI_SYSTEM:?Set verified Omni system address}"
: "${DESTINATION_PROXY:?Set verified destination proxy address}"
: "${SIGNER_ADDRESS:?Set public signer address}"
check() {
  local label="$1" rpc="$2" expected="$3" actual
  actual=$(cast chain-id --rpc-url "$rpc")
  [[ "$actual" == "$expected" ]] || { echo "$label chain mismatch: $actual != $expected" >&2; exit 1; }
  echo "$label chain: $actual"
  echo "$label signer balance: $(cast balance "$SIGNER_ADDRESS" --rpc-url "$rpc") wei"
}
check origin "$ORIGIN_RPC" "$ORIGIN_CHAIN_ID"
check omni "$OMNI_RPC" "$OMNI_CHAIN_ID"
check destination "$DESTINATION_RPC" "$DESTINATION_CHAIN_ID"
for pair in omni destination; do
  if [[ "$pair" == omni ]]; then rpc="$OMNI_RPC"; addr="$OMNI_SYSTEM"; else rpc="$DESTINATION_RPC"; addr="$DESTINATION_PROXY"; fi
  code=$(cast code "$addr" --rpc-url "$rpc")
  [[ "$code" != 0x && "$code" != 0x0 ]] || { echo "$pair: no contract bytecode; verify protocol documentation" >&2; exit 1; }
done
forge build
forge test -vv
echo "Read-only preflight passed. ABI, funding sufficiency and live callback are NOT verified."
