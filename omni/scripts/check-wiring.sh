#!/usr/bin/env bash
set -euo pipefail
: "${ORIGIN_RPC:?}" "${OMNI_RPC:?}" "${DESTINATION_RPC:?}"
: "${ORIGIN_ADDRESS:?}" "${REACTOR_ADDRESS:?}" "${DESTINATION_ADDRESS:?}"
: "${SIGNER_ADDRESS:?}" "${WATCHED_USER:?}" "${THRESHOLD:?}"
for address in "$ORIGIN_ADDRESS" "$REACTOR_ADDRESS" "$DESTINATION_ADDRESS" "$SIGNER_ADDRESS" "$WATCHED_USER"; do
  [[ "$address" =~ ^0x[0-9a-fA-F]{40}$ && "$address" != 0x0000000000000000000000000000000000000000 ]]
done
[[ "$THRESHOLD" =~ ^[0-9]+$ ]]
eq() {
  local label="$1" actual="$2" expected="$3"
  if [[ "${actual,,}" != "${expected,,}" ]]; then
    printf '%s: mismatch: %s != %s\n' "$label" "$actual" "$expected" >&2
    return 1
  fi
}
check_chain() {
  local rpc="$1" id="$2" address="$3" code
  eq chain "$(cast chain-id --rpc-url "$rpc")" "$id"
  code=$(cast code "$address" --rpc-url "$rpc")
  [[ "$code" =~ ^0x[0-9a-fA-F]+$ && "$code" != 0x0 ]]
}
check_chain "$ORIGIN_RPC" 84532 "$ORIGIN_ADDRESS"
check_chain "$OMNI_RPC" 5318007 "$REACTOR_ADDRESS"
check_chain "$DESTINATION_RPC" 1301 "$DESTINATION_ADDRESS"
getter() {
  local label="$1" rpc="$2" address="$3" signature="$4" expected="$5" actual
  actual=$(cast call "$address" "$signature" --rpc-url "$rpc")
  # Foundry can append a scientific-notation annotation to uint outputs.
  actual="${actual%% *}"
  eq "$label" "$actual" "$expected"
}
getter owner "$OMNI_RPC" "$REACTOR_ADDRESS" 'owner()(address)' "$SIGNER_ADDRESS"
case "${AUTOMATION_KIND:-signal}" in
  signal)
    getter origin "$OMNI_RPC" "$REACTOR_ADDRESS" 'origin()(address)' "$ORIGIN_ADDRESS"
    getter watchedUser "$OMNI_RPC" "$REACTOR_ADDRESS" 'watchedUser()(address)' "$WATCHED_USER"
    getter threshold "$OMNI_RPC" "$REACTOR_ADDRESS" 'threshold()(uint256)' "$THRESHOLD"
    ;;
  erc20_transfer)
    case "${TRANSFER_DIRECTION:-}" in
      incoming) inbound=true ;;
      outgoing) inbound=false ;;
      *) exit 1 ;;
    esac
    getter token "$OMNI_RPC" "$REACTOR_ADDRESS" 'token()(address)' "$ORIGIN_ADDRESS"
    getter wallet "$OMNI_RPC" "$REACTOR_ADDRESS" 'wallet()(address)' "$WATCHED_USER"
    getter minimum "$OMNI_RPC" "$REACTOR_ADDRESS" 'minimum()(uint256)' "$THRESHOLD"
    getter incoming "$OMNI_RPC" "$REACTOR_ADDRESS" 'incoming()(bool)' "$inbound"
    ;;
  *) exit 1 ;;
esac
getter originChain "$OMNI_RPC" "$REACTOR_ADDRESS" 'originChain()(uint256)' 84532
getter destinationChain "$OMNI_RPC" "$REACTOR_ADDRESS" 'destinationChain()(uint256)' 1301
case "${1:-}" in
  "") expected_recipient="$DESTINATION_ADDRESS" ;;
  --before-activation) expected_recipient=0x0000000000000000000000000000000000000000 ;;
  *) echo "Unknown wiring check mode" >&2; exit 1 ;;
esac
getter recipient "$OMNI_RPC" "$REACTOR_ADDRESS" 'recipient()(address)' "$expected_recipient"
getter system "$OMNI_RPC" "$REACTOR_ADDRESS" 'systemAddress()(address)' 0x8888888888888888888888888888888888888888
getter reactor "$DESTINATION_RPC" "$DESTINATION_ADDRESS" 'reactor()(address)' "$REACTOR_ADDRESS"
getter proxy "$DESTINATION_RPC" "$DESTINATION_ADDRESS" 'proxy()(address)' 0x775c9B990ADe401060B78D0e98684eEf8d2466C1
echo "Read-only wiring checks passed. Subscription health, source bytecode equivalence and callback delivery remain unverified."
