#!/usr/bin/env bash
# Read-only recovery of a mined Signal Origin; never broadcasts.
set -euo pipefail
dir=${1:?Existing evidence directory required}
: "${SIGNER_ADDRESS:?}" "${ORIGIN_RPC:?}" "${OMNI_RPC:?}" "${DESTINATION_RPC:?}"
[[ -s "$dir/origin.json" && -s "$dir/origin.receipt.json" ]]
# Only recover a first-attempt Origin with no later successful or pending sends.
for entry in reactor.json reactor.receipt.json destination.json destination.receipt.json activation.json addresses.env; do
  if [[ -s "$dir/$entry" ]]; then
    echo "Later deployment evidence exists: $entry; manual review required" >&2
    exit 1
  fi
done
for item in origin omni destination; do
  case "$item" in
    origin) rpc="$ORIGIN_RPC"; chain=84532; expected=1 ;;
    omni) rpc="$OMNI_RPC"; chain=5318007; expected=0 ;;
    destination) rpc="$DESTINATION_RPC"; chain=1301; expected=0 ;;
  esac
  [[ "$(cast chain-id --rpc-url "$rpc")" == "$chain" ]]
  for block in latest pending; do
    actual=$(cast nonce "$SIGNER_ADDRESS" --rpc-url "$rpc" --block "$block")
    [[ "$actual" == "$expected" ]] || { echo "$item $block nonce $actual, expected $expected; manual review required" >&2; exit 1; }
  done
done
address=$(python3 -c 'import json,re,sys; d=json.load(open(sys.argv[1])); a=d["deployedTo"]; assert re.fullmatch(r"0x[0-9a-fA-F]{40}",a); print(a)' "$dir/origin.json")
tx=$(python3 -c 'import json,re,sys; d=json.load(open(sys.argv[1])); t=d["transactionHash"]; assert re.fullmatch(r"0x[0-9a-fA-F]{64}",t); print(t)' "$dir/origin.json")
python3 scripts/check_deployment_receipt.py "$dir/origin.receipt.json" "$tx" "$SIGNER_ADDRESS" "$address"
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
cast receipt "$tx" --rpc-url "$ORIGIN_RPC" --json > "$tmp"
python3 scripts/check_deployment_receipt.py "$tmp" "$tx" "$SIGNER_ADDRESS" "$address"
actual=$(cast code "$address" --rpc-url "$ORIGIN_RPC")
expected=$(forge inspect src/Origin.sol:Origin deployedBytecode)
[[ "$actual" =~ ^0x[0-9a-fA-F]+$ && "${actual,,}" == "${expected,,}" ]] || { echo "Origin runtime bytecode mismatch" >&2; exit 1; }
echo "Existing Origin receipt, bytecode and nonces verified: $address" >&2
printf '%s\n' "$address"
