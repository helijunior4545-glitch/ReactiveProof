#!/usr/bin/env bash
set -Eeuo pipefail
shopt -s inherit_errexit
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
# Validate public parameters and explicit gas budgets before any send.
: "${ORIGIN_GAS_RESERVE_WEI:?Set origin deployment and signal gas budget}"
: "${OMNI_GAS_RESERVE_WEI:?Set Omni deployment and activation gas budget}"
: "${DESTINATION_GAS_RESERVE_WEI:?Set destination deployment gas budget}"
[[ "$SIGNER_ADDRESS" =~ ^0x[0-9a-fA-F]{40}$ && "$WATCHED_USER" =~ ^0x[0-9a-fA-F]{40}$ && "$SIGNER_ADDRESS" != 0x0000000000000000000000000000000000000000 && "$WATCHED_USER" != 0x0000000000000000000000000000000000000000 ]]
[[ "${OMNI_SYSTEM,,}" == 0x8888888888888888888888888888888888888888 && "${DESTINATION_PROXY,,}" == 0x775c9b990ade401060b78d0e98684eef8d2466c1 ]]
[[ "$DEPLOYMENT_DIR" == /* && ! -e "$DEPLOYMENT_DIR" ]]
for budget in "$ORIGIN_GAS_RESERVE_WEI" "$OMNI_GAS_RESERVE_WEI" "$DESTINATION_GAS_RESERVE_WEI"; do
  [[ "$budget" =~ ^[1-9][0-9]*$ ]]
done
AUTOMATION_KIND=${AUTOMATION_KIND:-signal}
case "$AUTOMATION_KIND" in
  signal) ;;
  erc20_transfer)
    : "${TOKEN_ADDRESS:?Existing Base Sepolia token required}" "${TRANSFER_DIRECTION:?incoming or outgoing}"
    [[ "$TOKEN_ADDRESS" =~ ^0x[0-9a-fA-F]{40}$ && "$TOKEN_ADDRESS" != 0x0000000000000000000000000000000000000000 ]]
    [[ "$TRANSFER_DIRECTION" == incoming || "$TRANSFER_DIRECTION" == outgoing ]]
    ;;
  *) echo "Unsupported automation kind" >&2; exit 1 ;;
esac
python3 - "$THRESHOLD" <<'PY'
import sys
if not 0 <= int(sys.argv[1]) < 2**256 or str(int(sys.argv[1])) != sys.argv[1]:
    raise SystemExit("Use a canonical uint256 threshold")
PY
# Fail before any broadcast or evidence-directory creation if the CLI is incompatible.
create_help=$(forge create --help)
for flag in --from --account --broadcast --json --value --constructor-args; do
  grep -Fq -- "$flag" <<< "$create_help" || { echo "forge create does not support $flag" >&2; exit 1; }
done
actual_signer=$(cast wallet address --account "$KEYSTORE_ACCOUNT")
[[ "${actual_signer,,}" == "${SIGNER_ADDRESS,,}" ]] || { echo "Keystore signer mismatch" >&2; exit 1; }
bash scripts/install-omni-lib.sh
bash scripts/preflight.sh
check_budget() {
  local label="$1" rpc="$2" funding="$3" reserve="$4" balance
  balance=$(cast balance "$SIGNER_ADDRESS" --rpc-url "$rpc")
  python3 - "$label" "$balance" "$funding" "$reserve" <<'PY'
import sys
label, balance, funding, reserve = sys.argv[1:]
if int(balance) < int(funding) + int(reserve):
    raise SystemExit(f"{label}: insufficient balance for specified funding and gas budget")
PY
}
check_budget origin "$ORIGIN_RPC" 0 "$ORIGIN_GAS_RESERVE_WEI"
check_budget omni "$OMNI_RPC" "$REACTOR_FUND_WEI" "$OMNI_GAS_RESERVE_WEI"
check_budget destination "$DESTINATION_RPC" "$DESTINATION_FUND_WEI" "$DESTINATION_GAS_RESERVE_WEI"
if [[ "$AUTOMATION_KIND" == erc20_transfer ]]; then
  code=$(cast code "$TOKEN_ADDRESS" --rpc-url "$ORIGIN_RPC")
  [[ "$code" =~ ^0x[0-9a-fA-F]+$ && "$code" != 0x0 ]]
fi
# Explicit recovery mode only: independently revalidate the original creation.
recovered_origin=
if [[ -n "${RESUME_ORIGIN_DIR:-}" ]]; then
  [[ "$AUTOMATION_KIND" == signal && "$RESUME_ORIGIN_DIR" == /* ]] || { echo "Recovery requires a Signal Origin and absolute evidence path" >&2; exit 1; }
  recovered_origin=$(bash scripts/recover-origin.sh "$RESUME_ORIGIN_DIR")
fi
mkdir "$DEPLOYMENT_DIR"
trap 'echo "Deployment stopped; inspect saved receipts and chain state before retrying." >&2' ERR
deploy() {
  local rpc="$1" label="$2" contract="$3" value="$4"; shift 4
  local args=()
  if (( $# )); then args=(--constructor-args "$@"); fi
  echo "Deploying $label on $rpc" >&2
  forge create "$contract" --rpc-url "$rpc" --account "$KEYSTORE_ACCOUNT" --from "$SIGNER_ADDRESS" --value "$value" --broadcast --json "${args[@]}" | tee "$DEPLOYMENT_DIR/$label.json" >&2
  local address tx
  address=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["deployedTo"])' "$DEPLOYMENT_DIR/$label.json")
  tx=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["transactionHash"])' "$DEPLOYMENT_DIR/$label.json")
  cast receipt "$tx" --rpc-url "$rpc" --json > "$DEPLOYMENT_DIR/$label.receipt.json"
  python3 scripts/check_deployment_receipt.py "$DEPLOYMENT_DIR/$label.receipt.json" "$tx" "$SIGNER_ADDRESS" "$address"
  local runtime
  runtime=$(cast code "$address" --rpc-url "$rpc")
  [[ "$runtime" =~ ^0x([0-9a-fA-F]{2})+$ ]] || { echo "$label: receipt validated but latest RPC has no runtime bytecode; do not redeploy" >&2; return 1; }
  printf '%s\n' "$address"
}
if [[ "$AUTOMATION_KIND" == erc20_transfer ]]; then
  origin="$TOKEN_ADDRESS"
  inbound=false
  if [[ "$TRANSFER_DIRECTION" == incoming ]]; then inbound=true; fi
  reactor=$(deploy "$OMNI_RPC" reactor src/TransferReactor.sol:TransferReactor "$REACTOR_FUND_WEI" "$ORIGIN_CHAIN_ID" "$origin" "$DESTINATION_CHAIN_ID" "$WATCHED_USER" "$THRESHOLD" "$inbound")
else
  if [[ -n "$recovered_origin" ]]; then
    origin="$recovered_origin"
    cp -- "$RESUME_ORIGIN_DIR/origin.json" "$RESUME_ORIGIN_DIR/origin.receipt.json" "$DEPLOYMENT_DIR/"
    echo "Reusing validated Origin: $origin" >&2
  else
    origin=$(deploy "$ORIGIN_RPC" origin src/Origin.sol:Origin 0)
  fi
  reactor=$(deploy "$OMNI_RPC" reactor src/Reactor.sol:Reactor "$REACTOR_FUND_WEI" "$ORIGIN_CHAIN_ID" "$origin" "$DESTINATION_CHAIN_ID" "$WATCHED_USER" "$THRESHOLD")
fi
destination=$(deploy "$DESTINATION_RPC" destination src/Destination.sol:Destination "$DESTINATION_FUND_WEI" "$DESTINATION_PROXY" "$reactor")
cast send "$reactor" 'activate(address)' "$destination" --rpc-url "$OMNI_RPC" --account "$KEYSTORE_ACCOUNT" --from "$SIGNER_ADDRESS" --json | tee "$DEPLOYMENT_DIR/activation.json"
python3 - "$DEPLOYMENT_DIR/activation.json" "$SIGNER_ADDRESS" "$reactor" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
if r["status"] not in (1,"0x1","0x01") or r["from"].lower()!=sys.argv[2].lower() or r["to"].lower()!=sys.argv[3].lower():
    raise SystemExit("Invalid activation receipt")
PY
[[ "$(cast call "$reactor" 'recipient()(address)' --rpc-url "$OMNI_RPC" | tr '[:upper:]' '[:lower:]')" == "$(echo "$destination" | tr '[:upper:]' '[:lower:]')" ]]
printf 'ORIGIN_ADDRESS=%s\nREACTOR_ADDRESS=%s\nDESTINATION_ADDRESS=%s\n' "$origin" "$reactor" "$destination" > "$DEPLOYMENT_DIR/addresses.env"
printf 'Origin: %s\nReactor: %s\nDestination: %s\n' "$origin" "$reactor" "$destination"
export ORIGIN_ADDRESS="$origin" REACTOR_ADDRESS="$reactor" DESTINATION_ADDRESS="$destination"
export ORIGIN_RPC OMNI_RPC DESTINATION_RPC WATCHED_USER THRESHOLD SIGNER_ADDRESS AUTOMATION_KIND
export TRANSFER_DIRECTION="${TRANSFER_DIRECTION:-}"
printf 'AUTOMATION_KIND=%s\nTRANSFER_DIRECTION=%s\nWATCHED_USER=%s\nTHRESHOLD=%s\n' "$AUTOMATION_KIND" "$TRANSFER_DIRECTION" "$WATCHED_USER" "$THRESHOLD" >> "$DEPLOYMENT_DIR/addresses.env"
bash scripts/check-wiring.sh
echo "Deployment wiring checked; independently confirm the subscription before publishing signals."
