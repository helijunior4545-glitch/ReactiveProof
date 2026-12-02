"""Strict creation-input comparison with stage-specific public diagnostics."""
import hashlib
import json
import re
import sys


def hex_bytes(value, label, *, empty=False):
    if not isinstance(value, str) or not re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", value):
        raise ValueError(f"{label}: expected 0x-prefixed even-length hex")
    result = bytes.fromhex(value[2:])
    if not result and not empty:
        raise ValueError(f"{label}: empty")
    return result


def check(stage, tx, expected_hash, signer, bytecode, args):
    if not isinstance(tx, dict):
        raise ValueError(f"{stage}: missing RPC transaction object")
    for key, expected in (("hash", expected_hash), ("from", signer)):
        if str(tx.get(key, "")).lower() != expected.lower():
            raise ValueError(f"{stage}: transaction {key} mismatch")
    if "to" not in tx or tx["to"] is not None:
        raise ValueError(f"{stage}: not a creation transaction")
    if "input" not in tx:
        raise ValueError(f"{stage}: RPC input missing; fields={','.join(sorted(tx))}")
    actual = hex_bytes(tx["input"], f"{stage} RPC input")
    code = hex_bytes(bytecode.strip(), f"{stage} local creation bytecode")
    constructor = hex_bytes(args.strip(), f"{stage} constructor args", empty=True)
    expected = code + constructor
    if actual == expected:
        return f"{stage}: exact creation input verified ({len(actual)} bytes)"
    first = next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b), min(len(actual),len(expected)))
    args_match = not constructor or (len(actual)>=len(constructor) and actual.endswith(constructor))
    raise ValueError(
        f"{stage}: creation input mismatch; actual_bytes={len(actual)} "
        f"expected_bytes={len(expected)} constructor_bytes={len(constructor)} "
        f"constructor_suffix_matches={args_match} first_difference_byte={first} "
        f"actual_sha256={hashlib.sha256(actual).hexdigest()} "
        f"expected_sha256={hashlib.sha256(expected).hexdigest()}"
    )


if __name__ == "__main__":
    stage, path, tx, signer, bytecode, args = sys.argv[1:]
    try:
        with open(path) as source:
            print(check(stage, json.load(source), tx, signer, bytecode, args))
    except (ValueError, TypeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
