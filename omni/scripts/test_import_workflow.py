import unittest
from import_workflow import plan_env

class ImportWorkflowTests(unittest.TestCase):
    def plan(self):
        return {"schema":"reactiveproof.workflow.v1","kind":"incoming","wallet":"0x"+"1"*40,"token":"0x"+"2"*40,
                "minimum":str(2**256-1),"nodes":[{"id":"trigger","type":"incoming","chain_id":84532},
                {"id":"condition","type":"minimum_amount","chain_id":5318007},{"id":"action","type":"record_alert","chain_id":1301}],
                "edges":[["trigger","condition"],["condition","action"]],
                "deployment":{"environment":{"ORIGIN_RPC":"https://untrusted.example","KEYSTORE_ACCOUNT":"other","CONFIRM_TESTNET_DEPLOY":"YES"}}}
    def test_allowlist(self):
        result=plan_env(self.plan())
        self.assertEqual(result,{"AUTOMATION_KIND":"erc20_transfer","WATCHED_USER":"0x"+"1"*40,"TOKEN_ADDRESS":"0x"+"2"*40,"TRANSFER_DIRECTION":"incoming","THRESHOLD":str(2**256-1)})
    def test_invalid(self):
        for patch in ({"minimum":str(2**256)},{"minimum":"1; echo bad"},{"wallet":"0x"+"0"*40},{"token":"$(echo bad)"},{"edges":[]},{"nodes":[]},{"kind":"unknown"}):
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                plan_env(dict(self.plan(),**patch))
    def test_signal(self):
        plan=self.plan()
        plan.update(kind="signal",token="")
        plan["nodes"][0]["type"]="signal"
        self.assertEqual(plan_env(plan)["AUTOMATION_KIND"],"signal")
        self.assertNotIn("TOKEN_ADDRESS",plan_env(plan))
