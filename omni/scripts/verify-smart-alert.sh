#!/usr/bin/env bash
set -euo pipefail
: "${ORIGIN_RPC:?}" "${OMNI_RPC:?}" "${DESTINATION_RPC:?}"
: "${ORIGIN_TX:?}" "${REACTIVE_TX:?}" "${DESTINATION_TX:?}"
: "${ORIGIN_ADDRESS:?}" "${REACTOR_ADDRESS:?}" "${DESTINATION_ADDRESS:?}"
: "${EVIDENCE_DIR:?}"
[[ "$(cast chain-id --rpc-url "$ORIGIN_RPC")" == 84532 ]]
[[ "$(cast chain-id --rpc-url "$OMNI_RPC")" == 5318007 ]]
[[ "$(cast chain-id --rpc-url "$DESTINATION_RPC")" == 1301 ]]
export ORIGIN_ADDRESS REACTOR_ADDRESS DESTINATION_ADDRESS ORIGIN_TX REACTIVE_TX DESTINATION_TX
if [[ -n "${ORIGIN_LOG_INDEX:-}" ]]; then export ORIGIN_LOG_INDEX; fi
mkdir "$EVIDENCE_DIR"
cast receipt "$ORIGIN_TX" --rpc-url "$ORIGIN_RPC" --json > "$EVIDENCE_DIR/origin.json"
cast receipt "$REACTIVE_TX" --rpc-url "$OMNI_RPC" --json > "$EVIDENCE_DIR/reactive.json"
cast receipt "$DESTINATION_TX" --rpc-url "$DESTINATION_RPC" --json > "$EVIDENCE_DIR/destination.json"
export AUTOMATION_KIND="${AUTOMATION_KIND:-signal}"
case "$AUTOMATION_KIND" in
  signal) signature='Signal(address,uint256,uint256)' ;;
  erc20_transfer)
    : "${WATCHED_USER:?}" "${THRESHOLD:?}" "${TRANSFER_DIRECTION:?}"
    export WATCHED_USER THRESHOLD TRANSFER_DIRECTION
    signature='Transfer(address,address,uint256)' ;;
  *) exit 1 ;;
esac
SIGNAL_TOPIC=$(cast keccak "$signature")
export SIGNAL_TOPIC
export REQUEST_TOPIC=$(cast keccak 'Requested(bytes32,address,uint256)')
export ALERT_TOPIC=$(cast keccak 'AlertRecorded(bytes32,address,uint256,uint256)')
export EXPECTED_ID
# Derive the expected identifier from the actual origin log, not a supplied ID.
index=$(python3 - "$EVIDENCE_DIR/origin.json" <<'PY'
import json,os,sys
r=json.load(open(sys.argv[1]))
logs=[l for l in r['logs'] if l['address'].lower()==os.environ['ORIGIN_ADDRESS'].lower() and l['topics'][0].lower()==os.environ['SIGNAL_TOPIC'].lower()]
if "ORIGIN_LOG_INDEX" in os.environ:
    logs=[l for l in logs if int(str(l["logIndex"]),0)==int(os.environ["ORIGIN_LOG_INDEX"])]
if len(logs)!=1:
    raise SystemExit("Expected one origin event; specify ORIGIN_LOG_INDEX for multiple events")
print(int(logs[0]['logIndex'],16) if isinstance(logs[0]['logIndex'],str) else logs[0]['logIndex'])
PY
)
EXPECTED_ID=$(cast keccak "$(cast abi-encode 'f(uint256,address,uint256,uint256)' "$(cast chain-id --rpc-url "$ORIGIN_RPC")" "$ORIGIN_ADDRESS" "$(cast to-dec "$ORIGIN_TX")" "$index")")
python3 "$(dirname "$0")/verify_receipts.py" "$EVIDENCE_DIR"
