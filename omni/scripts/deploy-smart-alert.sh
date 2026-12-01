#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${SIGNER_ADDRESS:?Public signer address required}"
: "${KEYSTORE_ACCOUNT:?Encrypted Foundry keystore account required}"
: "${WATCHED_USER:?Public watched address required}"
: "${THRESHOLD:?Threshold required}"
: "${REACTOR_FUND_WEI:?Reactive operating funds required}"
: "${DESTINATION_FUND_WEI:?Destination operating funds required}"
: "${DEPLOYMENT_DIR:?New deployment evidence directory required}"
[[ "$THRESHOLD" =~ ^[0-9]+$ && "$REACTOR_FUND_WEI" =~ ^[1-9][0-9]*$ && "$DESTINATION_FUND_WEI" =~ ^[1-9][0-9]*$ ]] || exit 1
[[ "${CONFIRM_TESTNET_DEPLOY:-}" == YES ]] || { echo "Explicit testnet deployment confirmation required"; exit 1; }
[[ "$ORIGIN_CHAIN_ID" == 84532 && "$OMNI_CHAIN_ID" == 5318007 && "$DESTINATION_CHAIN_ID" == 1301 ]] || { echo "Only configured testnets permitted"; exit 1; }
bash scripts/install-omni-lib.sh
bash scripts/preflight.sh
mkdir "$DEPLOYMENT_DIR"
deploy() {
  local rpc="$1" label="$2" contract="$3" value="$4"; shift 4
  local args=()
  if (( $# )); then args=(--constructor-args "$@"); fi
  forge create "$contract" --rpc-url "$rpc" --account "$KEYSTORE_ACCOUNT" --sender "$SIGNER_ADDRESS" --value "$value" --broadcast --json "${args[@]}" | tee "$DEPLOYMENT_DIR/$label.json" >&2
  python3 -c 'import json,sys; x=json.load(open(sys.argv[1])); print(x["deployedTo"])' "$DEPLOYMENT_DIR/$label.json"
}
origin=$(deploy "$ORIGIN_RPC" origin src/Origin.sol:Origin 0)
reactor=$(deploy "$OMNI_RPC" reactor src/Reactor.sol:Reactor "$REACTOR_FUND_WEI" "$ORIGIN_CHAIN_ID" "$origin" "$DESTINATION_CHAIN_ID" "$WATCHED_USER" "$THRESHOLD")
destination=$(deploy "$DESTINATION_RPC" destination src/Destination.sol:Destination "$DESTINATION_FUND_WEI" "$DESTINATION_PROXY" "$reactor")
cast send "$reactor" 'activate(address)' "$destination" --rpc-url "$OMNI_RPC" --account "$KEYSTORE_ACCOUNT" --from "$SIGNER_ADDRESS" --json | tee "$DEPLOYMENT_DIR/activation.json"
[[ "$(cast call "$reactor" 'recipient()(address)' --rpc-url "$OMNI_RPC" | tr '[:upper:]' '[:lower:]')" == "$(echo "$destination" | tr '[:upper:]' '[:lower:]')" ]]
printf 'Origin: %s\nReactor: %s\nDestination: %s\n' "$origin" "$reactor" "$destination"
echo "Deployment submitted; independently verify receipts and subscription before publishing signals."
