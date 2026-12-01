#!/usr/bin/env bash
set -euo pipefail
: "${ORIGIN_RPC:?}" "${ORIGIN_ADDRESS:?}" "${WATCHED_USER:?}" "${KEYSTORE_ACCOUNT:?}" "${SIGNAL_VALUE:?}" "${SIGNAL_RECEIPT:?}"
[[ "${CONFIRM_TESTNET_SIGNAL:-}" == YES ]] || { echo "Explicit testnet signal confirmation required" >&2; exit 1; }
[[ "$SIGNAL_VALUE" =~ ^(0|[1-9][0-9]{0,77})$ ]]
python3 - "$SIGNAL_VALUE" <<'PY'
import sys
if int(sys.argv[1]) >= 2**256:
    raise SystemExit("Signal value exceeds uint256")
PY
[[ "$(cast chain-id --rpc-url "$ORIGIN_RPC")" == 84532 ]]
[[ "$ORIGIN_ADDRESS" =~ ^0x[0-9a-fA-F]{40}$ && "$WATCHED_USER" =~ ^0x[0-9a-fA-F]{40}$ && "$ORIGIN_ADDRESS" != 0x0000000000000000000000000000000000000000 && "$WATCHED_USER" != 0x0000000000000000000000000000000000000000 ]]
[[ "$(cast code "$ORIGIN_ADDRESS" --rpc-url "$ORIGIN_RPC")" != 0x ]]
# Refuse to overwrite a receipt, including when a previous send was interrupted.
(set -o noclobber; : > "$SIGNAL_RECEIPT")
cast send "$ORIGIN_ADDRESS" 'publish(uint256)' "$SIGNAL_VALUE" --rpc-url "$ORIGIN_RPC" --account "$KEYSTORE_ACCOUNT" --from "$WATCHED_USER" --json > "$SIGNAL_RECEIPT"
python3 - "$SIGNAL_RECEIPT" "$WATCHED_USER" "$ORIGIN_ADDRESS" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
if r["status"] not in (1,"0x1","0x01") or r["from"].lower()!=sys.argv[2].lower() or r["to"].lower()!=sys.argv[3].lower():
    raise SystemExit("Unexpected or failed origin receipt")
print("Origin transaction:",r["transactionHash"])
print("Inspect the reaction and callback at https://lasna.reactscan.net/")
PY
