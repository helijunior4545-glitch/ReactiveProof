"""Explicit local CLI transport for read-only evidence collection only."""
import json
import subprocess
from urllib.parse import urlsplit

READ_METHODS = frozenset(("eth_chainId", "eth_blockNumber", "eth_getTransactionReceipt", "eth_getLogs"))
MAX_BYTES = 262144

def cast_rpc(url, method, params):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment or parsed.query:
        raise ValueError("Use a public HTTPS RPC endpoint for the local Cast transport")
    if method not in READ_METHODS or not isinstance(params, list):
        raise ValueError("Read-only evidence methods only")
    try:
        result = subprocess.run(
            ["cast", "rpc", "--rpc-url", url, "--raw", method, json.dumps(params, separators=(",", ":"))],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=20, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("Cast transport unavailable or timed out") from None
    if result.returncode != 0 or len(result.stdout) > MAX_BYTES:
        raise ValueError("Cast RPC failed or exceeded result limit")
    return json.loads(result.stdout)
