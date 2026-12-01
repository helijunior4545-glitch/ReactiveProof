import unittest
from testnet_probe import NETWORKS, READ_FALLBACKS, probe
from urllib.error import HTTPError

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

    def test_origin_read_fallback(self):
        fallback=READ_FALLBACKS["origin"][0]
        calls=[]
        def rpc(url,method,params):
            calls.append((url,method))
            if url==NETWORKS[0][2]:
                raise HTTPError(url,429,"sensitive provider detail",None,None)
            chain=84532 if url==fallback else next(n[1] for n in NETWORKS if n[2]==url)
            return {"eth_chainId":hex(chain),"eth_blockNumber":"0x10","eth_getCode":"0x6000"}[method]
        report=probe(rpc)
        origin=report["stages"][0]
        self.assertTrue(report["all_checks_passed"])
        self.assertTrue(origin["fallback_used"])
        self.assertEqual(origin["rpc"],fallback)
        self.assertEqual(origin["attempts"][0]["http_status"],429)
        self.assertEqual(origin["attempts"][0]["status"],"rpc_error")
        self.assertEqual(origin["attempts"][1]["observed_chain"],84532)
        self.assertNotIn("sensitive provider detail",str(report))
        self.assertEqual([m for u,m in calls if u==fallback],["eth_chainId","eth_blockNumber"])

    def test_wrong_chain_does_not_trigger_fallback(self):
        calls=[]
        def rpc(url,method,params):
            calls.append(url)
            if url==NETWORKS[0][2]:
                return "0x1"
            raise TimeoutError()
        report=probe(rpc)
        self.assertFalse(report["all_checks_passed"])
        self.assertEqual(report["stages"][0]["status"],"wrong_chain")
        self.assertNotIn(READ_FALLBACKS["origin"][0],calls)

    def test_all_origin_endpoints_fail(self):
        def rpc(url,method,params):
            raise HTTPError(url,503,"unavailable",None,None)
        report=probe(rpc)
        self.assertFalse(report["all_checks_passed"])
        self.assertEqual(len(report["stages"][0]["attempts"]),2)
        self.assertEqual(report["stages"][0]["status"],"rpc_error")
