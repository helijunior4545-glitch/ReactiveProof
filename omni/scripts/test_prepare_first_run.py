import unittest
from prepare_first_run import prepare,signal_plan
from import_workflow import plan_env
from testnet_probe import NETWORKS

class FirstRunTests(unittest.TestCase):
    signer="0x"+"1"*40
    def rpc(self,url,method,params):
        chain=next(n[1] for n in NETWORKS if n[2]==url)
        if method=="eth_getBalance":
            self.assertEqual(params,[self.signer,"latest"])
        return {"eth_chainId":hex(chain),"eth_blockNumber":"0x10","eth_getCode":"0x6000",
                "eth_getBalance":"0x64"}[method]

    def test_plan_and_balances(self):
        plan,report=prepare(self.signer,"100",call=self.rpc)
        self.assertEqual(plan_env(plan)["WATCHED_USER"],self.signer)
        self.assertEqual(plan_env(plan)["THRESHOLD"],"100")
        self.assertEqual([s["status"] for s in report["stages"]],["balance_observed"]*3)
        self.assertFalse(report["configured_budget_met"])
        self.assertFalse(report["deployment_verified"])
        self.assertFalse(report["callback_verified"])

    def test_budgets(self):
        _,report=prepare(self.signer,"100",{"origin":"100","reaction":"101","destination":"1"},self.rpc)
        self.assertEqual(report["stages"][1]["shortfall_wei"],"1")
        self.assertFalse(report["configured_budget_met"])
        _,report=prepare(self.signer,"100",dict.fromkeys(("origin","reaction","destination"),"100"),self.rpc)
        self.assertTrue(report["configured_budget_met"])

    def test_rejects_invalid_input(self):
        for signer,minimum in (("0x"+"0"*40,"100"),(self.signer,"100; echo bad"),(self.signer,str(2**256))):
            with self.assertRaises(ValueError):
                signal_plan(signer,minimum)
        for budgets in ({"origin":"100"},dict.fromkeys(("origin","reaction","destination"),"0")):
            with self.assertRaises(ValueError):
                prepare(self.signer,"100",budgets,self.rpc)

    def test_wrong_chain_at_balance_check(self):
        seen={}
        def rpc(url,method,params):
            if method=="eth_chainId":
                seen[url]=seen.get(url,0)+1
                if seen[url]>1:
                    return "0x1"
            return self.rpc(url,method,params)
        _,report=prepare(self.signer,"100",call=rpc)
        self.assertEqual([s["status"] for s in report["stages"]],["wrong_chain"]*3)
        self.assertFalse(report["configured_budget_met"])
