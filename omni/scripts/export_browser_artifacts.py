"""Export only allowlisted, linked creation bytecode and audited constructor signatures."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = {
    "Origin": ([], "nonpayable"),
    "Reactor": (["uint256", "address", "uint256", "address", "uint256"], "payable"),
    "TransferReactor": (["uint256", "address", "uint256", "address", "uint256", "bool"], "payable"),
    "Destination": (["address", "address"], "payable"),
}

def export(commit):
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Expected a full source commit SHA")
    contracts = {}
    for name, (types, mutability) in SPECS.items():
        artifact = json.loads((ROOT / "out" / (name + ".sol") / (name + ".json")).read_text())
        creation = artifact["bytecode"]
        code = creation["object"]
        if not re.fullmatch(r"0x(?:[a-fA-F0-9]{2})+", code) or creation.get("linkReferences"):
            raise ValueError(f"{name}: unresolved or invalid creation bytecode")
        if len(bytes.fromhex(code[2:])) > 49152:
            raise ValueError(f"{name}: initcode too large")
        constructors = [item for item in artifact["abi"] if item["type"] == "constructor"]
        if not constructors and name == "Origin":
            constructors = [{"inputs": [], "stateMutability": "nonpayable"}]
        if len(constructors) != 1 or [x["type"] for x in constructors[0]["inputs"]] != types or constructors[0]["stateMutability"] != mutability:
            raise ValueError(f"{name}: unexpected constructor ABI")
        contracts[name] = {"bytecode": code.lower(), "constructor": types,
                           "sha256": hashlib.sha256(bytes.fromhex(code[2:])).hexdigest()}
    getters = {}
    for name, signatures in {
        "Reactor": ["owner()", "origin()", "watchedUser()", "threshold()", "originChain()", "destinationChain()", "recipient()", "systemAddress()"],
        "Destination": ["reactor()", "proxy()"],
    }.items():
        artifact = json.loads((ROOT / "out" / (name + ".sol") / (name + ".json")).read_text())
        identifiers = artifact["methodIdentifiers"]
        getters[name] = {}
        for signature in signatures:
            selector = identifiers[signature]
            if not re.fullmatch(r"[a-f0-9]{8}", selector):
                raise ValueError("Invalid method identifier")
            getters[name][signature] = "0x" + selector
    reactor = json.loads((ROOT / "out" / "Reactor.sol" / "Reactor.json").read_text())
    selector = reactor["methodIdentifiers"]["activate(address)"]
    if not re.fullmatch(r"[a-f0-9]{8}", selector):
        raise ValueError("Invalid activation selector")
    origin = json.loads((ROOT / "out" / "Origin.sol" / "Origin.json").read_text())
    publish = origin["methodIdentifiers"]["publish(uint256)"]
    if not re.fullmatch(r"[a-f0-9]{8}", publish):
        raise ValueError("Invalid publish selector")
    import subprocess
    topic = subprocess.check_output(["cast", "keccak", "Signal(address,uint256,uint256)"], text=True).strip()
    if not re.fullmatch(r"0x[a-f0-9]{64}", topic):
        raise ValueError("Invalid Signal topic")
    return {"schema": "reactiveproof.browser-contracts.v1", "events": {"signal": topic}, "actions": {"activate": "0x" + selector, "publish": "0x" + publish}, "getters": getters, "commit": commit,
            "compiler": "0.8.29", "contracts": contracts}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    bundle = export(args.commit)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(bundle, sort_keys=True, separators=(",", ":")) + "\n")
    print("Exported four linked creation artifacts for", args.commit)
