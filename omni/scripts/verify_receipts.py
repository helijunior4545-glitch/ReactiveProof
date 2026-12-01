import json
import re
import os
import sys
from pathlib import Path

def verify(root, env):
    kind = env.get("AUTOMATION_KIND", "signal")
    if kind not in ("signal", "erc20_transfer"):
        raise ValueError("Unsupported automation kind")
    transfer = kind == "erc20_transfer"
    direction = env.get("TRANSFER_DIRECTION")
    if transfer and direction not in ("incoming", "outgoing"):
        raise ValueError("Invalid transfer direction")
    def event(name, address, topic, tx):
        receipt = json.loads((root / (name + ".json")).read_text())
        if receipt["status"] not in (1, "0x1", "0x01"):
            raise ValueError("Failed transaction: " + name)
        if receipt["transactionHash"].lower() != env[tx].lower():
            raise ValueError("Transaction mismatch: " + name)
        matches = [l for l in receipt["logs"] if l["address"].lower() == env[address].lower() and l["topics"] and l["topics"][0].lower() == env[topic].lower()]
        if name == "origin" and env.get("ORIGIN_LOG_INDEX") is not None:
            matches = [l for l in matches if int(str(l.get("logIndex", "-1")), 0) == int(env["ORIGIN_LOG_INDEX"])]
        if len(matches) != 1:
            raise ValueError("Expected one matching event: " + name)
        log = matches[0]
        if len(log["topics"]) != 3 or any(not re.fullmatch(r"0x[0-9a-fA-F]{64}", t) for t in log["topics"]):
            raise ValueError("Malformed topics: " + name)
        size = 128 if name == "destination" else 64
        if not re.fullmatch(r"0x[0-9a-fA-F]{" + str(size) + "}", log["data"]):
            raise ValueError("Malformed data: " + name)
        if name == "origin" and int(log["topics"][1], 16) >= 2**160:
            raise ValueError("Malformed user address")
        return log
    origin = event("origin", "ORIGIN_ADDRESS", "SIGNAL_TOPIC", "ORIGIN_TX")
    request = event("reactive", "REACTOR_ADDRESS", "REQUEST_TOPIC", "REACTIVE_TX")
    alert = event("destination", "DESTINATION_ADDRESS", "ALERT_TOPIC", "DESTINATION_TX")
    if request["topics"][1].lower() != env["EXPECTED_ID"].lower() or alert["topics"][1].lower() != env["EXPECTED_ID"].lower():
        raise ValueError("Event identifier mismatch")
    user = origin["topics"][2 if transfer and direction == "incoming" else 1].lower()
    if transfer:
        if any(int(t, 16) >= 2**160 for t in origin["topics"][1:]):
            raise ValueError("Malformed transfer addresses")
        if user != "0x" + env["WATCHED_USER"][2:].lower().zfill(64):
            raise ValueError("Watched wallet mismatch")
        if int(origin["data"],16) < int(env["THRESHOLD"]):
            raise ValueError("Transfer below configured threshold")
    if not user == request["topics"][2].lower() == alert["topics"][2].lower():
        raise ValueError("User mismatch")
    values = [int(l["data"][2:66], 16) for l in (origin, request, alert)]
    if len(set(values)) != 1:
        raise ValueError("Signal value mismatch")
    return {"status": "correlated_receipts", "id": env["EXPECTED_ID"], "value": str(values[0]), "transactions": {k: env[k] for k in ("ORIGIN_TX", "REACTIVE_TX", "DESTINATION_TX")}, "limitation": "Receipt correlation only; verify trusted RPCs, deployed bytecode and callback caller separately."}

if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = verify(root, os.environ)
    (root / "correlation.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
