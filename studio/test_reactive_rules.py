from django.test import TestCase, Client
from django.urls import reverse

class RuleTests(TestCase):
    def test_create_and_list(self):
        url=reverse("reactive_rules")
        result=self.client.post(url,{"name":"Alert","threshold":100})
        self.assertEqual(result.status_code,201)
        self.assertEqual(result.json()["status"],"draft")
        self.assertEqual(self.client.get(url).json()["rules"],[result.json()])
    def test_session_isolation(self):
        url=reverse("reactive_rules")
        self.client.post(url,{"name":"Private","threshold":1})
        self.assertEqual(Client().get(url).json()["rules"],[])
    def test_invalid_threshold(self):
        url=reverse("reactive_rules")
        for value in (-1,1000000001,"bad"):
            self.assertEqual(self.client.post(url,{"name":"Alert","threshold":value}).status_code,400)
    def test_csrf(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse("reactive_rules"),{"name":"Alert","threshold":1}).status_code,403)
    def test_limit(self):
        url=reverse("reactive_rules")
        for i in range(20):
            self.assertEqual(self.client.post(url,{"name":str(i),"threshold":i}).status_code,201)
        self.assertEqual(self.client.post(url,{"name":"Extra","threshold":1}).status_code,409)

    def test_templates_create_isolated_drafts(self):
        catalog=self.client.get(reverse("reactive_templates")).json()
        self.assertFalse(catalog["live"])
        self.assertEqual(len(catalog["templates"]),3)
        for preset in catalog["templates"]:
            self.assertTrue(preset["requires_deployment"])
            result=self.client.post(reverse("reactive_rules"),{"name":preset["name"],"threshold":preset["threshold"]})
            self.assertEqual(result.status_code,201)
            self.assertEqual(result.json()["status"],"draft")
            self.assertEqual(result.json()["threshold"],preset["threshold"])
        self.assertEqual(Client().get(reverse("reactive_rules")).json()["rules"],[])
        self.assertEqual(self.client.post(reverse("reactive_templates")).status_code,405)

    def test_transfer_plan_exact_uint256_and_validation(self):
        from django.test import Client
        url=reverse("reactive_transfer_plan")
        form={"token":"0x"+"12"*20,"wallet":"0x"+"34"*20,"direction":"incoming","minimum":str(2**256-1),"sample":str(2**256-1)}
        result=self.client.post(url,form)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()["minimum_raw"],str(2**256-1))
        self.assertTrue(result.json()["matched"])
        self.assertFalse(result.json()["live"])
        self.assertEqual(result.json()["transactions"],[])
        self.assertFalse(self.client.post(url,dict(form,sample="0")).json()["matched"])
        for patch in ({"sample":str(2**256)},{"token":"0x"+"0"*40},{"wallet":"invalid"},{"direction":"both"}):
            self.assertEqual(self.client.post(url,dict(form,**patch)).status_code,400)
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,form).status_code,403)
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertContains(self.client.get("/studio/wallet-watch/"),"Watch any wallet")

    def test_operator_receipt_console(self):
        from unittest.mock import patch
        from django.contrib.auth import get_user_model
        from django.test import Client
        url="/studio/api/inspect-execution/"
        hashes={key:"0x"+str(i)*64 for i,key in enumerate(("origin","reaction","destination"),1)}
        self.assertEqual(self.client.post(url,hashes).status_code,403)
        user=get_user_model().objects.create_user(username="receipt-operator",is_staff=True)
        self.client.force_login(user)
        with patch.dict("os.environ",{"REACTIVE_ORIGIN_RPC":"","REACTIVE_OMNI_RPC":"","REACTIVE_DESTINATION_RPC":""}):
            result=self.client.post(url,hashes).json()
            self.assertFalse(result["correlation_verified"])
            self.assertEqual([x["status"] for x in result["receipts"]],["not_configured"]*3)
        self.assertEqual(self.client.post(url,dict(hashes,origin="bad")).status_code,400)
        csrf_client=Client(enforce_csrf_checks=True)
        csrf_client.force_login(user)
        self.assertEqual(csrf_client.post(url,hashes).status_code,403)
        self.assertContains(self.client.get("/studio/evidence/"),"Inspect receipts")
        with patch.dict("os.environ",{"REACTIVE_ORIGIN_RPC":"https://rpc.example","REACTIVE_OMNI_RPC":"","REACTIVE_DESTINATION_RPC":""}), patch("studio.reactive_evidence.rpc",side_effect=["0x14a34",{"transactionHash":hashes["origin"],"status":"0x1","blockNumber":"0x10","logs":[]}]):
            result=self.client.post(url,hashes).json()
            self.assertEqual(result["receipts"][0]["status"],"success")
            self.assertFalse(result["correlation_verified"])
        with patch.dict("os.environ",{"REACTIVE_ORIGIN_RPC":"https://rpc.example","REACTIVE_OMNI_RPC":"","REACTIVE_DESTINATION_RPC":""}), patch("studio.reactive_evidence.rpc",return_value="0x1"):
            self.assertEqual(self.client.post(url,hashes).json()["receipts"][0]["status"],"rpc_error")

    def test_correlation_vectors_and_rpc(self):
        from unittest.mock import patch
        from django.contrib.auth import get_user_model
        from studio.reactive_correlation import keccak, topic, word
        self.assertEqual(keccak(b"").hex(),"c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(topic("Transfer(address,address,uint256)"),"0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef")
        user=get_user_model().objects.create_user(username="correlation-operator",is_staff=True)
        self.client.force_login(user)
        stages=("origin","reaction","destination")
        form={s:"0x"+str(i)*64 for i,s in enumerate(stages,1)}
        form.update({s+"_contract":"0x"+str(i)*40 for i,s in enumerate(stages,1)})
        form.update(kind="incoming",wallet="0x"+"4"*40,minimum="100")
        event_id="0x"+keccak(word(84532)+word(int(form["origin_contract"],16))+bytes.fromhex(form["origin"][2:])+word(3)).hex()
        w="0x"+form["wallet"][2:].zfill(64)
        sigs=("Transfer(address,address,uint256)","Requested(bytes32,address,uint256)","AlertRecorded(bytes32,address,uint256,uint256)")
        receipts=[]
        for i,s in enumerate(stages):
            topics=[topic(sigs[i]),"0x"+word(5).hex() if i==0 else event_id,w]
            data="0x"+word(100).hex()+(word(999).hex() if i==2 else "")
            receipts.append({"status":"0x1","transactionHash":form[s],"blockNumber":"0x10","logs":[{"address":form[s+"_contract"],"topics":topics,"data":data,"logIndex":"0x3"}]})
        env={k:"https://rpc.example" for k in ("REACTIVE_ORIGIN_RPC","REACTIVE_OMNI_RPC","REACTIVE_DESTINATION_RPC")}
        def run(data):
            responses=[item for pair in zip(map(hex,(84532,5318007,1301)),receipts) for item in pair]
            with patch.dict("os.environ",env),patch("studio.reactive_evidence.rpc",side_effect=responses):
                return self.client.post("/studio/api/inspect-execution/",data).json()
        self.assertTrue(run(form)["correlation_verified"])
        self.assertEqual(run(dict(form,minimum="101"))["correlation_status"],"mismatch")
        self.assertEqual(run(dict(form,kind="outgoing"))["correlation_status"],"mismatch")
        self.assertEqual(run(dict(form,log_index="4"))["correlation_status"],"mismatch")
        receipts[2]["logs"][0]["topics"][1]="0x"+word(9).hex()
        self.assertFalse(run(form)["correlation_verified"])
