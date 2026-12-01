"""Validate mined contract creation receipts before proceeding."""
import json
import re
import sys

def check(receipt, tx, signer, address):
    for value, length in ((tx,64),(signer,40),(address,40)):
        if not re.fullmatch(r"0x[0-9a-fA-F]{" + str(length) + "}", value):
            raise ValueError("Invalid expected hash or address")
    if receipt.get("status") not in (1,"0x1","0x01"):
        raise ValueError("Creation transaction failed")
    for key, expected in (("transactionHash",tx),("from",signer),("contractAddress",address)):
        if str(receipt.get(key,"")).lower() != expected.lower():
            raise ValueError("Creation receipt mismatch: " + key)
    if receipt.get("to") is not None:
        raise ValueError("Not a contract creation receipt")

if __name__ == "__main__":
    with open(sys.argv[1]) as source:
        check(json.load(source), *sys.argv[2:])
