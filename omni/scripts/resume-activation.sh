#!/usr/bin/env bash
# Recover three mined Signal creations; never redeploy. Default is read-only.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
old=${1:?Existing deployment evidence directory required}
mode=${2:-}
[[ "$old" == /* && -d "$old" ]]
[[ "$mode" == "" || "$mode" == --activate ]]
: "${SIGNER_ADDRESS:?}" "${ORIGIN_RPC:?}" "${OMNI_RPC:?}" "${DESTINATION_RPC:?}"
: "${WATCHED_USER:?}" "${THRESHOLD:?}" "${OMNI_SYSTEM:?}" "${DESTINATION_PROXY:?}"
[[ "${AUTOMATION_KIND:-signal}" == signal ]]
[[ "${OMNI_SYSTEM,,}" == 0x8888888888888888888888888888888888888888 && "${DESTINATION_PROXY,,}" == 0x775c9b990ade401060b78d0e98684eef8d2466c1 ]]
[[ ! -s "$old/activation.json" && ! -e "$old/addresses.env" ]] || { echo "Activation evidence exists; manual review required" >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
trap 'echo "Recovery stopped; inspect the last stage and current receipts/nonces before retrying." >&2' ERR
for stage in origin reactor destination; do
  case "$stage" in
    origin) rpc="$ORIGIN_RPC"; chain=84532 ;;
    reactor) rpc="$OMNI_RPC"; chain=5318007 ;;
    destination) rpc="$DESTINATION_RPC"; chain=1301 ;;
  esac
  echo "===== Checking $stage / chain $chain =====" >&2
  [[ "$(cast chain-id --rpc-url "$rpc")" == "$chain" ]]
  for block in latest pending; do
    n=$(cast nonce "$SIGNER_ADDRESS" --rpc-url "$rpc" --block "$block")
    [[ "$n" == 1 ]] || { echo "$stage $block nonce=$n; expected 1; stop for manual review" >&2; exit 1; }
  done
  read -r address tx < <(python3 -c 'import json,re,sys; d=json.load(open(sys.argv[1])); a,t=d["deployedTo"],d["transactionHash"]; assert re.fullmatch(r"0x[0-9a-fA-F]{40}",a) and re.fullmatch(r"0x[0-9a-fA-F]{64}",t); print(a,t)' "$old/$stage.json")
  cast receipt "$tx" --rpc-url "$rpc" --json > "$tmp/$stage.receipt.json"
  python3 scripts/check_deployment_receipt.py "$tmp/$stage.receipt.json" "$tx" "$SIGNER_ADDRESS" "$address"
  code=$(cast code "$address" --rpc-url "$rpc")
  [[ "$code" =~ ^0x([0-9a-fA-F]{2})+$ ]] || { echo "$stage: no runtime bytecode at latest; check RPC/receipt block" >&2; exit 1; }
  echo "$stage address=$address tx=$tx runtime_bytes=$(( (${#code}-2)/2 ))" >&2
  case "$stage" in
    origin) export ORIGIN_ADDRESS="$address" ;;
    reactor) export REACTOR_ADDRESS="$address" ;;
    destination) export DESTINATION_ADDRESS="$address" ;;
  esac
done
export AUTOMATION_KIND=signal TRANSFER_DIRECTION=
bash scripts/check-wiring.sh --before-activation
# Match actual deployment calldata to current compiled creation bytecode + constructor arguments.
# This also distinguishes the three contracts even when their addresses are identical.
mismatches=0
for stage in origin reactor destination; do
  case "$stage" in
    origin) rpc="$ORIGIN_RPC"; contract=src/Origin.sol:Origin; args=0x ;;
    reactor) rpc="$OMNI_RPC"; contract=src/Reactor.sol:Reactor
      args=$(cast abi-encode "constructor(uint256,address,uint256,address,uint256)" 84532 "$ORIGIN_ADDRESS" 1301 "$WATCHED_USER" "$THRESHOLD") ;;
    destination) rpc="$DESTINATION_RPC"; contract=src/Destination.sol:Destination
      args=$(cast abi-encode "constructor(address,address)" "$DESTINATION_PROXY" "$REACTOR_ADDRESS") ;;
  esac
  bytecode=$(forge inspect "$contract" bytecode)
  tx=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["transactionHash"])' "$old/$stage.json")
  # Read the canonical transaction object rather than cast tx's presentation.
  cast rpc --rpc-url "$rpc" eth_getTransactionByHash "$tx" > "$tmp/$stage.tx.json"
  python3 scripts/check_creation_input.py "$stage" "$tmp/$stage.tx.json" "$tx" "$SIGNER_ADDRESS" "$bytecode" "$args" || mismatches=1
done
[[ "$mismatches" == 0 ]] || { echo "Creation verification failed; no activation sent" >&2; exit 1; }
echo "===== THREE CREATIONS VERIFIED; REACTOR NOT ACTIVATED ====="
if [[ "$mode" != --activate ]]; then
  echo "Read-only recovery complete. No transaction sent."
  exit 0
fi
: "${KEYSTORE_ACCOUNT:?}" "${DEPLOYMENT_DIR:?}" "${OMNI_GAS_RESERVE_WEI:?}"
[[ "${CONFIRM_TESTNET_ACTIVATE:-}" == YES && "$DEPLOYMENT_DIR" == /* && ! -e "$DEPLOYMENT_DIR" ]]
[[ "$OMNI_GAS_RESERVE_WEI" =~ ^[1-9][0-9]*$ ]]
actual=$(cast wallet address --account "$KEYSTORE_ACCOUNT")
[[ "${actual,,}" == "${SIGNER_ADDRESS,,}" ]]
gas=$(cast estimate "$REACTOR_ADDRESS" 'activate(address)' "$DESTINATION_ADDRESS" --from "$SIGNER_ADDRESS" --rpc-url "$OMNI_RPC")
price=$(cast gas-price --rpc-url "$OMNI_RPC")
balance=$(cast balance "$SIGNER_ADDRESS" --rpc-url "$OMNI_RPC")
python3 - "$gas" "$price" "$balance" "$OMNI_GAS_RESERVE_WEI" <<'PY'
import sys
gas,price,balance,budget=map(int,sys.argv[1:])
estimate=gas*price*3
print(f"Activation estimate with 3x margin: {estimate} wei")
if not 0<estimate<=budget<=balance:
    raise SystemExit("Activation gas budget not met")
PY
# Do not retry after an ambiguous broadcast.
mkdir "$DEPLOYMENT_DIR"
for stage in origin reactor destination; do
  cp -- "$old/$stage.json" "$tmp/$stage.receipt.json" "$DEPLOYMENT_DIR/"
done
[[ "$(cast nonce "$SIGNER_ADDRESS" --rpc-url "$OMNI_RPC" --block latest)" == 1 && "$(cast nonce "$SIGNER_ADDRESS" --rpc-url "$OMNI_RPC" --block pending)" == 1 ]]
cast send "$REACTOR_ADDRESS" 'activate(address)' "$DESTINATION_ADDRESS" --rpc-url "$OMNI_RPC" --account "$KEYSTORE_ACCOUNT" --from "$SIGNER_ADDRESS" --json | tee "$DEPLOYMENT_DIR/activation.json"
python3 - "$DEPLOYMENT_DIR/activation.json" "$SIGNER_ADDRESS" "$REACTOR_ADDRESS" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
if r["status"] not in (1,"0x1","0x01") or r["from"].lower()!=sys.argv[2].lower() or r["to"].lower()!=sys.argv[3].lower():
    raise SystemExit("Invalid activation receipt")
PY
bash scripts/check-wiring.sh
printf 'ORIGIN_ADDRESS=%s\nREACTOR_ADDRESS=%s\nDESTINATION_ADDRESS=%s\nAUTOMATION_KIND=signal\nTRANSFER_DIRECTION=\nWATCHED_USER=%s\nTHRESHOLD=%s\n' "$ORIGIN_ADDRESS" "$REACTOR_ADDRESS" "$DESTINATION_ADDRESS" "$WATCHED_USER" "$THRESHOLD" > "$DEPLOYMENT_DIR/addresses.env"
echo "Activation receipt and wiring verified. Confirm subscription and test real callback separately."
