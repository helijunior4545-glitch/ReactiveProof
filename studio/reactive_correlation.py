"""Read-only event correlation; not a proof of deployed code or chain finality."""
import re

# Keccak-f[1600], Ethereum padding (0x01), not NIST SHA3 padding.
MASK=(1<<64)-1
RC=(0x1,0x8082,0x800000000000808a,0x8000000080008000,0x808b,0x80000001,
    0x8000000080008081,0x8000000000008009,0x8a,0x88,0x80008009,0x8000000a,
    0x8000808b,0x800000000000008b,0x8000000000008089,0x8000000000008003,
    0x8000000000008002,0x8000000000000080,0x800a,0x800000008000000a,
    0x8000000080008081,0x8000000000008080,0x80000001,0x8000000080008008)
ROT=(0,1,62,28,27,36,44,6,55,20,3,10,43,25,39,41,45,15,21,8,18,2,61,56,14)
def rol(n,k):
    return ((n<<k)|(n>>(64-k)))&MASK

def keccak(data):
    rate=136
    pad=bytearray(data)
    pad.append(1)
    pad.extend(b"\x00"*((-len(pad))%rate))
    pad[-1]|=128
    a=[0]*25
    for offset in range(0,len(pad),rate):
        for i in range(rate//8):
            a[i]^=int.from_bytes(pad[offset+8*i:offset+8*i+8],"little")
        for rc in RC:
            c=[a[x]^a[x+5]^a[x+10]^a[x+15]^a[x+20] for x in range(5)]
            d=[c[(x-1)%5]^rol(c[(x+1)%5],1) for x in range(5)]
            b=[0]*25
            for y in range(5):
                for x in range(5):
                    i=x+5*y
                    b[y+5*((2*x+3*y)%5)]=rol(a[i]^d[x],ROT[i])
            for y in range(5):
                for x in range(5):
                    a[x+5*y]=b[x+5*y]^((~b[(x+1)%5+5*y])&b[(x+2)%5+5*y])
            a[0]^=rc
    return b"".join(v.to_bytes(8,"little") for v in a)[:32]

def topic(signature):
    return "0x"+keccak(signature.encode()).hex()

def word(n):
    return n.to_bytes(32,"big")

def hexword(value, size=64):
    if not isinstance(value,str) or not re.fullmatch(r"0x[0-9a-fA-F]{"+str(size)+"}",value):
        raise ValueError("Malformed event encoding")
    return value.lower()

def correlate(receipts, plan):
    """Inputs must be receipts fetched from configured chain-checked RPCs."""
    kind=plan["kind"]
    if kind not in ("signal","incoming","outgoing"):
        raise ValueError("Invalid automation kind")
    signatures=("Signal(address,uint256,uint256)" if kind=="signal" else "Transfer(address,address,uint256)",
                "Requested(bytes32,address,uint256)","AlertRecorded(bytes32,address,uint256,uint256)")
    selected=[]
    for stage,signature in zip(("origin","reaction","destination"),signatures):
        receipt=receipts[stage]
        if receipt.get("status")!="0x1":
            raise ValueError("Transaction did not succeed")
        emitter=plan[stage+"_contract"].lower()
        matches=[]
        for log in receipt["logs"]:
            if not isinstance(log,dict):
                raise ValueError("Malformed receipt log")
            topics=log.get("topics")
            if str(log.get("address","")).lower()!=emitter or not isinstance(topics,list) or not topics or str(topics[0]).lower()!=topic(signature):
                continue
            if stage=="origin" and plan.get("log_index") is not None and int(log["logIndex"],16)!=plan["log_index"]:
                continue
            matches.append(log)
        if len(matches)!=1:
            raise ValueError("Expected exactly one matching "+stage+" event")
        log=matches[0]
        if log.get("removed",False) or len(log["topics"])!=3:
            raise ValueError("Malformed or removed event")
        topics=[hexword(t) for t in log["topics"]]
        data=hexword(log["data"],128 if stage=="destination" else 64)
        selected.append((topics,data,log))
    origin,react,dest=selected
    index=origin[2]["logIndex"]
    if not isinstance(index,str) or not re.fullmatch(r"0x[0-9a-fA-F]{1,64}",index):
        raise ValueError("Invalid origin log index")
    tx=hexword(receipts["origin"]["transactionHash"])
    expected="0x"+keccak(word(84532)+word(int(plan["origin_contract"],16))+bytes.fromhex(tx[2:])+word(int(index,16))).hex()
    if react[0][1]!=expected or dest[0][1]!=expected:
        raise ValueError("Event identifier mismatch")
    user=origin[0][2 if kind=="incoming" else 1]
    if int(user,16)>=2**160 or (kind!="signal" and any(int(t,16)>=2**160 for t in origin[0][1:])):
        raise ValueError("Invalid address padding")
    if user!="0x"+plan["wallet"][2:].lower().zfill(64) or react[0][2]!=user or dest[0][2]!=user:
        raise ValueError("Watched wallet mismatch")
    amounts=[int(event[1][2:66],16) for event in selected]
    if len(set(amounts))!=1 or amounts[0]<plan["minimum"]:
        raise ValueError("Amount or threshold mismatch")
    return {"event_id":expected,"value_raw":str(amounts[0]),"wallet":"0x"+user[-40:],"origin_log_index":str(int(index,16)),
            "kind":kind,"contracts":{stage:plan[stage+"_contract"].lower() for stage in ("origin","reaction","destination")}}
