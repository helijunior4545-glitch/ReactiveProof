import unittest
from testnet_probe import NETWORKS, probe

class TestnetProbeTests(unittest.TestCase):
    def test_success(self):
        calls=[]
        def rpc(url,method,params):
            calls.append((url,method,params))
            chain=next(n[1] for n in NETWORKS if n[2]==url)
            return {"eth_chainId":hex(chain),"eth_blockNumber":"0x10","eth_getCode":"0x6000"}[method]
        report=probe(rpc)
        self.assertTrue(report["all_checks_passed"])
        self.assertFalse(report["deployment_verified"])
        self.assertFalse(report["callback_verified"])
        self.assertEqual(len(calls),8)
        self.assertEqual(report["stages"][1]["code_bytes"],2)
        self.assertEqual({c[1] for c in calls},{"eth_chainId","eth_blockNumber","eth_getCode"})

    def test_fail_closed(self):
        def rpc(url,method,params):
            if url==NETWORKS[0][2]:
                return "0x1"
            if url==NETWORKS[1][2]:
                if method=="eth_chainId": return hex(5318007)
                if method=="eth_blockNumber": return "0x10"
                return "0x"
            raise TimeoutError("sensitive detail")
        report=probe(rpc)
        self.assertFalse(report["all_checks_passed"])
        self.assertEqual([s["status"] for s in report["stages"]],["wrong_chain","infrastructure_unconfirmed","rpc_error"])
        self.assertNotIn("sensitive detail",str(report))
