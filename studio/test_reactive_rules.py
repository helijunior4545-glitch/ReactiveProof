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

    def test_event_monitor_filters_and_rpc_validation(self):
        from unittest.mock import patch
        from django.contrib.auth import get_user_model
        from studio.reactive_correlation import topic, word
        url=reverse("reactive_query_events")
        form={"kind":"incoming","contract":"0x"+"1"*40,"wallet":"0x"+"2"*40,"blocks":"100","minimum":"10"}
        self.assertEqual(self.client.post(url,form).status_code,403)
        user=get_user_model().objects.create_user(username="event-operator",is_staff=True)
        self.client.force_login(user)
        self.assertContains(self.client.get("/studio/events/"),"Discover events")
        self.assertEqual(self.client.post(url,dict(form,blocks="501")).status_code,400)
        self.assertEqual(self.client.post(url,dict(form,contract="0x"+"0"*40)).status_code,400)
        env={"REACTIVE_ORIGIN_RPC":"https://rpc.example"}
        w="0x"+form["wallet"][2:].zfill(64)
        log={"address":form["contract"],"topics":[topic("Transfer(address,address,uint256)"),"0x"+word(7).hex(),w],"data":"0x"+word(15).hex(),"blockNumber":"0x64","blockHash":"0x"+"3"*64,"logIndex":"0x1","transactionHash":"0x"+"4"*64}
        def run(data,logs,chain="0x14a34"):
            with patch.dict("os.environ",env),patch("studio.reactive_events.rpc",side_effect=[chain,"0xc8",logs]) as mocked:
                result=self.client.post(url,data)
                if result.status_code==200:
                    query=mocked.call_args_list[-1].args[2][0]
                    self.assertEqual(query["address"],form["contract"])
                    self.assertEqual(query["topics"][-1],w)
                return result
        log["blockNumber"]="0x65"
        response=run(form,[log])
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["count"],1)
        self.assertEqual(response.json()["next_end_block"],"100")
        self.assertEqual(run(dict(form,minimum="16"),[log]).json()["count"],0)
        for malformed in ([dict(log,removed=True)],[dict(log,address="0x"+"9"*40)],[dict(log,blockNumber="0x1")],[log,log],[log]*201):
            self.assertEqual(run(form,malformed).status_code,502)
        self.assertEqual(run(form,[log],chain="0x1").status_code,502)
        self.assertEqual(run(dict(form,end_block="201"),[log]).status_code,502)
        with patch.dict("os.environ",{"REACTIVE_ORIGIN_RPC":""}):
            self.assertEqual(self.client.post(url,form).json()["status"],"not_configured")
        csrf_client=Client(enforce_csrf_checks=True)
        csrf_client.force_login(user)
        self.assertEqual(csrf_client.post(url,form).status_code,403)

    def test_visual_workflow_preview_and_session_drafts(self):
        url=reverse("reactive_workflow_plans")
        form={"name":"Wallet alert","kind":"incoming","wallet":"0x"+"1"*40,"token":"0x"+"2"*40,"minimum":str(2**256-1),"sample":str(2**256-1)}
        preview=self.client.post(url,form).json()
        self.assertTrue(preview["preview"]["matched"])
        self.assertFalse(preview["live"])
        self.assertEqual(preview["deployment"]["environment"]["THRESHOLD"],form["minimum"])
        self.assertEqual(preview["deployment"]["environment"]["TRANSFER_DIRECTION"],"incoming")
        self.assertEqual(preview["edges"],[["trigger","condition"],["condition","action"]])
        self.assertEqual(self.client.get(url).json()["drafts"],[])
        self.assertFalse(self.client.post(url,dict(form,sample="0")).json()["preview"]["matched"])
        saved=self.client.post(url,dict(form,action="save"))
        self.assertEqual(saved.status_code,201)
        draft_id=saved.json()["id"]
        self.assertEqual(Client().get(url).json()["drafts"],[])
        self.assertEqual(Client().post(url,dict(form,action="delete",id=draft_id)).status_code,404)
        self.assertEqual(self.client.post(url,dict(form,action="save",id=draft_id,name="Updated")).status_code,200)
        self.assertEqual(self.client.get(url).json()["drafts"][0]["plan"]["name"],"Updated")
        self.assertEqual(self.client.post(url,{"action":"delete","id":draft_id}).status_code,200)
        self.assertEqual(self.client.get(url).json()["drafts"],[])
        for patch in ({"minimum":str(2**256)},{"minimum":"1.0"},{"minimum":"1e3"},{"wallet":"0x"+"0"*40},{"token":""},{"kind":"arbitrary"}):
            self.assertEqual(self.client.post(url,dict(form,**patch)).status_code,400)
        signal=self.client.post(url,dict(form,kind="signal",token="")).json()
        self.assertNotIn("TOKEN_ADDRESS",signal["deployment"]["environment"])
        self.assertEqual(signal["deployment"]["environment"]["AUTOMATION_KIND"],"signal")
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,form).status_code,403)
        self.assertContains(self.client.get("/studio/designer/"),"Workflow designer")
    def test_visual_workflow_draft_limit(self):
        url=reverse("reactive_workflow_plans")
        form={"name":"Signal","kind":"signal","wallet":"0x"+"1"*40,"minimum":"0","sample":"0","action":"save"}
        for i in range(20):
            self.assertEqual(self.client.post(url,form).status_code,201)
        self.assertEqual(self.client.post(url,form).status_code,409)

    def test_workflow_catalog_boundary_previews(self):
        from studio.reactive_workflows import WORKFLOW_CATALOG
        url=reverse("reactive_workflow_plans")
        self.assertEqual({item["kind"] for item in WORKFLOW_CATALOG},{"incoming","outgoing","signal"})
        for item in WORKFLOW_CATALOG:
            with self.subTest(kind=item["kind"]):
                form={"name":item["name"],"kind":item["kind"],"wallet":"0x"+"1"*40,
                      "token":"" if item["kind"]=="signal" else "0x"+"2"*40,
                      "minimum":item["minimum"],"sample":item["sample"]}
                report=self.client.post(url,form).json()
                cases=report["preview"]["boundary_cases"]
                self.assertEqual([c["case"] for c in cases],["below","at","above"])
                self.assertEqual([c["value_raw"] for c in cases],["99","100","101"])
                self.assertEqual([c["matched"] for c in cases],[False,True,True])
                self.assertEqual(report["deployment"]["status"],"not_deployed")
                self.assertFalse(report["live"])
                self.assertEqual(report["preview"]["transactions"],[])
                zero=self.client.post(url,dict(form,minimum="0")).json()["preview"]["boundary_cases"]
                self.assertIsNone(zero[0]["value_raw"])
                self.assertEqual(zero[0]["expected_action"],"outside_uint256")
                self.assertTrue(zero[1]["matched"])
                maximum=self.client.post(url,dict(form,minimum=str(2**256-1))).json()["preview"]["boundary_cases"]
                self.assertEqual(maximum[1]["value_raw"],str(2**256-1))
                self.assertIsNone(maximum[2]["value_raw"])
        self.assertEqual(self.client.get(url).json()["drafts"],[])

    def test_guided_trace_discovery(self):
        from unittest.mock import patch
        from django.contrib.auth import get_user_model
        from studio.reactive_correlation import topic, keccak, word
        url=reverse("reactive_discover_trace")
        form={"kind":"incoming","origin":"0x"+"1"*64,"origin_contract":"0x"+"1"*40,
              "reaction_contract":"0x"+"2"*40,"destination_contract":"0x"+"3"*40,
              "wallet":"0x"+"4"*40,"minimum":"100","log_index":"3","blocks":"100"}
        self.assertEqual(self.client.post(url,form).status_code,403)
        user=get_user_model().objects.create_user(username="trace-operator",is_staff=True)
        self.client.force_login(user)
        event_id="0x"+keccak(word(84532)+word(int(form["origin_contract"],16))+bytes.fromhex(form["origin"][2:])+word(3)).hex()
        wallet="0x"+form["wallet"][2:].zfill(64)
        stages=("origin","reaction","destination")
        signatures=("Transfer(address,address,uint256)","Requested(bytes32,address,uint256)","AlertRecorded(bytes32,address,uint256,uint256)")
        txs=[form["origin"],"0x"+"2"*64,"0x"+"3"*64]
        receipts={}
        for i,stage in enumerate(stages):
            log={"address":form[stage+"_contract"],"topics":[topic(signatures[i]),"0x"+word(5).hex() if i==0 else event_id,wallet],
                 "data":"0x"+word(100).hex()+(word(999).hex() if i==2 else ""),"logIndex":"0x3","blockNumber":"0x10","blockHash":"0x"+"9"*64,"transactionHash":txs[i]}
            receipts[stage]={"status":"0x1","transactionHash":txs[i],"blockNumber":"0x10","logs":[log]}
        env={k:"https://rpc.example" for k in ("REACTIVE_ORIGIN_RPC","REACTIVE_OMNI_RPC","REACTIVE_DESTINATION_RPC")}
        def inspect(url,chain,tx,raw,stage):
            raw[stage]=receipts[stage]
            return {"status":"success","transaction":tx,"block":"16","log_count":1}
        def scan(url,data):
            self.assertEqual(data["event_id"],event_id)
            stage="reaction" if data["kind"]=="reaction" else "destination"
            return {"from_block":"1","to_block":"100","events":[{"transaction":receipts[stage]["transactionHash"]}]}
        with patch.dict("os.environ",env),patch("studio.reactive_trace.inspect_receipt",side_effect=inspect),patch("studio.reactive_trace.scan",side_effect=scan):
            result=self.client.post(url,form).json()
            self.assertTrue(result["correlation_verified"])
            self.assertEqual(result["status"],"matched")
            self.assertEqual([s["transaction"] for s in result["stages"]],txs)
            self.assertEqual(self.client.post(url,dict(form,minimum="101")).json()["status"],"below_threshold")
            self.assertEqual(self.client.post(url,dict(form,log_index="4")).json()["stages"][0]["status"],"event_mismatch")
        with patch.dict("os.environ",env),patch("studio.reactive_trace.inspect_receipt",side_effect=inspect),patch("studio.reactive_trace.scan",return_value={"from_block":"1","to_block":"100","events":[]}):
            result=self.client.post(url,form).json()
            self.assertFalse(result["correlation_verified"])
            self.assertEqual(result["stages"][2]["status"],"not_found_in_window")
        self.assertEqual(self.client.post(url,dict(form,blocks="501")).status_code,400)
        csrf_client=Client(enforce_csrf_checks=True)
        csrf_client.force_login(user)
        self.assertEqual(csrf_client.post(url,form).status_code,403)
        self.assertContains(self.client.get("/studio/"),'id="trace-discovery"',count=1)

    def test_downstream_scan_event_id_filter(self):
        from unittest.mock import patch
        from studio.reactive_events import scan
        from studio.reactive_correlation import topic,word
        address="0x"+"1"*40
        wallet="0x"+"2"*40
        event_id="0x"+word(42).hex()
        data={"kind":"reaction","contract":address,"wallet":wallet,"blocks":100,"end_block":None,"minimum":0,"event_id":event_id}
        log={"address":address,"topics":[topic("Requested(bytes32,address,uint256)"),event_id,"0x"+wallet[2:].zfill(64)],
             "data":"0x"+word(10).hex(),"blockNumber":"0x64","blockHash":"0x"+"3"*64,"logIndex":"0x1","transactionHash":"0x"+"4"*64}
        with patch("studio.reactive_events.rpc",side_effect=[hex(5318007),"0x64",[log]]) as mocked:
            self.assertEqual(scan("https://rpc.example",data)["count"],1)
            self.assertEqual(mocked.call_args_list[-1].args[2][0]["topics"][1],event_id)
        log["topics"][1]="0x"+word(43).hex()
        with patch("studio.reactive_events.rpc",side_effect=[hex(5318007),"0x64",[log]]):
            with self.assertRaises(ValueError):
                scan("https://rpc.example",data)

    def test_deployment_readiness(self):
        from unittest.mock import patch
        from django.contrib.auth import get_user_model
        url=reverse("reactive_deployment_readiness")
        form={"signer":"0x"+"1"*40,"origin_budget":"10","reaction_budget":"20","destination_budget":"30"}
        self.assertEqual(self.client.post(url,form).status_code,403)
        user=get_user_model().objects.create_user(username="readiness-operator",is_staff=True)
        self.client.force_login(user)
        env={k:"https://rpc.example" for k in ("REACTIVE_ORIGIN_RPC","REACTIVE_OMNI_RPC","REACTIVE_DESTINATION_RPC")}
        responses=[hex(84532),"0xa",hex(5318007),"0x14","0x6000",hex(1301),"0x1e","0x6000"]
        with patch.dict("os.environ",env),patch("studio.reactive_readiness.rpc",side_effect=responses):
            result=self.client.post(url,form).json()
            self.assertTrue(result["configured_budget_met"])
            self.assertFalse(result["deployment_verified"])
        responses[3]="0x13"
        with patch.dict("os.environ",env),patch("studio.reactive_readiness.rpc",side_effect=responses):
            result=self.client.post(url,form).json()
            self.assertFalse(result["configured_budget_met"])
            self.assertEqual(result["stages"][1]["status"],"insufficient_balance")
        responses[4]="0x"
        with patch.dict("os.environ",env),patch("studio.reactive_readiness.rpc",side_effect=responses):
            self.assertEqual(self.client.post(url,form).json()["stages"][1]["status"],"infrastructure_unconfirmed")
        self.assertEqual(self.client.post(url,dict(form,signer="0x"+"0"*40)).status_code,400)
        self.assertEqual(self.client.post(url,dict(form,origin_budget="0")).status_code,400)
        self.assertContains(self.client.get("/studio/"),'id="readiness-form"',count=1)

    def test_public_evidence_snapshot(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from django.core.management import call_command, CommandError
        from studio.reactive_correlation import topic, keccak, word
        from studio.reactive_public_evidence import SCHEMA, summarize
        stages=("origin","reaction","destination")
        plan={s:"0x"+str(i)*64 for i,s in enumerate(stages,1)}
        plan.update({s+"_contract":"0x"+str(i)*40 for i,s in enumerate(stages,1)})
        plan.update(kind="signal",wallet="0x"+"4"*40,minimum="100",log_index="3")
        event_id="0x"+keccak(word(84532)+word(int(plan["origin_contract"],16))+bytes.fromhex(plan["origin"][2:])+word(3)).hex()
        w="0x"+plan["wallet"][2:].zfill(64)
        sigs=("Signal(address,uint256,uint256)","Requested(bytes32,address,uint256)","AlertRecorded(bytes32,address,uint256,uint256)")
        receipts={}
        for i,s in enumerate(stages):
            topics=[topic(sigs[i]),w if i==0 else event_id,"0x"+word(1).hex() if i==0 else w]
            receipts[s]={"status":"0x1","transactionHash":plan[s],"blockNumber":"0x10",
                         "logs":[{"address":plan[s+"_contract"],"topics":topics,"data":"0x"+word(100).hex()+(word(999).hex() if i==2 else ""),"logIndex":"0x3"}]}
        manifest={"schema":SCHEMA,"execution":{"plan":plan,"receipts":receipts}}
        self.assertTrue(summarize(manifest)["execution"]["correlation_verified_in_snapshot"])
        self.assertFalse(summarize(manifest)["execution"]["live_rpc_verified"])
        with TemporaryDirectory() as directory:
            file=Path(directory)/"public.json"
            env={k:"https://rpc.example" for k in ("REACTIVE_ORIGIN_RPC","REACTIVE_OMNI_RPC","REACTIVE_DESTINATION_RPC")}
            def inspect(url,chain,tx,raw,stage):
                raw[stage]=receipts[stage]
                return {"status":"success"}
            with patch.dict("os.environ",env),patch("studio.management.commands.export_reactive_evidence.inspect_receipt",side_effect=inspect):
                call_command("export_reactive_evidence",output=str(file),**plan)
                with self.assertRaises(CommandError):
                    call_command("export_reactive_evidence",output=str(file),**plan)
            with patch("studio.reactive_public_evidence.MANIFEST",file):
                result=Client().get(reverse("reactive_public_evidence")).json()
                self.assertEqual(result["status"],"published_snapshot")
                self.assertEqual(result["execution"]["event_id"],event_id)
                self.assertContains(Client().get("/studio/"),plan["destination"])
                self.assertEqual(Client().post(reverse("reactive_public_evidence")).status_code,405)
                corrupted=json.loads(file.read_text())
                corrupted["execution"]["receipts"]["destination"]["logs"][0]["topics"][1]="0x"+word(99).hex()
                file.write_text(json.dumps(corrupted))
                self.assertEqual(Client().get(reverse("reactive_public_evidence")).json()["status"],"unavailable")

    def test_workflow_session_response_is_not_cacheable(self):
        url=reverse("reactive_workflow_plans")
        for response in (self.client.get(url), self.client.post(url,{"name":"Fresh draft","kind":"signal","wallet":"0x"+"1"*40,"minimum":"1","sample":"2","action":"save"}),self.client.get(url)):
            self.assertIn("no-store",response.headers["Cache-Control"])
            self.assertIn("private",response.headers["Cache-Control"])
        self.assertEqual(len(self.client.get(url).json()["drafts"]),1)

    def test_local_trace_handoff(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from django.core.management import call_command, CommandError
        from studio.reactive_correlation import topic, word
        from studio.management.commands.trace_reactive_execution import load_deployment, receipt_parameters
        from io import StringIO
        address="0x"+"1"*40
        tx="0x"+"1"*64
        with TemporaryDirectory() as directory:
            root=Path(directory)
            addresses=root/"addresses.env"
            addresses.write_text("ORIGIN_ADDRESS="+address+"\nREACTOR_ADDRESS=0x"+"2"*40+"\nDESTINATION_ADDRESS=0x"+"3"*40+"\nAUTOMATION_KIND=signal\nTRANSFER_DIRECTION=\nWATCHED_USER=0x"+"4"*40+"\nTHRESHOLD=100\n")
            receipt=root/"signal.json"
            log={"address":address,"topics":[topic("Signal(address,uint256,uint256)")],"logIndex":"0x3"}
            receipt.write_text(json.dumps({"transactionHash":tx,"logs":[log]}))
            plan=load_deployment(addresses)
            self.assertEqual(receipt_parameters(receipt,plan),{"origin":tx,"log_index":"3"})
            report={"correlation_verified":False,"status":"incomplete","stages":[]}
            args={"deployment_dir":directory,"origin_receipt":str(receipt),"output":str(root/"trace.json"),"snapshot":str(root/"snapshot.json"),"stdout":StringIO()}
            with patch("studio.management.commands.trace_reactive_execution.trace_execution",return_value=report),patch("studio.management.commands.trace_reactive_execution.call_command") as export:
                with self.assertRaises(CommandError):
                    call_command("trace_reactive_execution",**args)
                export.assert_not_called()
            self.assertEqual(json.loads((root/"trace.json").read_text()),report)
            self.assertFalse((root/"snapshot.json").exists())
            result={"correlation_verified":True,"status":"matched","stages":[{"stage":s,"transaction":"0x"+str(i)*64} for i,s in enumerate(("origin","reaction","destination"),1)]}
            args["output"]=str(root/"matched.json")
            with patch("studio.management.commands.trace_reactive_execution.trace_execution",return_value=result) as discover,patch("studio.management.commands.trace_reactive_execution.call_command") as export:
                call_command("trace_reactive_execution",**args)
                self.assertEqual(discover.call_args.args[0]["log_index"],3)
                self.assertEqual(export.call_args.kwargs["destination"],"0x"+"3"*64)
                with self.assertRaises(CommandError):
                    call_command("trace_reactive_execution",**args)
            receipt.write_text(json.dumps({"transactionHash":tx,"logs":[log,dict(log,logIndex="0x4")]}))
            with self.assertRaises(ValueError):
                receipt_parameters(receipt,plan)
            self.assertEqual(receipt_parameters(receipt,plan,4)["log_index"],"4")
            addresses.write_text(addresses.read_text()+"ORIGIN_RPC=$(bad)\n")
            with self.assertRaises(ValueError):
                load_deployment(addresses)

    def test_workbench_export_import_contract(self):
        import json
        import subprocess
        import sys
        from pathlib import Path
        from tempfile import TemporaryDirectory
        script=Path(__file__).resolve().parents[1]/"omni"/"scripts"/"import_workflow.py"
        with TemporaryDirectory() as directory:
            file=Path(directory)/"plan.json"
            for kind in ("signal","incoming","outgoing"):
                for minimum in ("0",str(2**256-1)):
                    with self.subTest(kind=kind,minimum=minimum):
                        wallet="0x"+"A"*40
                        token="" if kind=="signal" else "0x"+"B"*40
                        response=self.client.post(reverse("reactive_workflow_plans"),{"action":"preview","name":"Interoperability","kind":kind,"wallet":wallet,"token":token,"minimum":minimum,"sample":minimum})
                        self.assertEqual(response.status_code,200)
                        plan=response.json()
                        expected=plan["deployment"]["environment"].copy()
                        self.assertFalse(plan["live"])
                        self.assertEqual(plan["preview"]["transactions"],[])
                        self.assertEqual(expected["THRESHOLD"],minimum)
                        self.assertEqual(expected["WATCHED_USER"],wallet.lower())
                        # The importer must reconstruct public inputs rather than trust embedded commands.
                        plan["deployment"]["environment"].update(ORIGIN_RPC="https://untrusted.invalid",CONFIRM_TESTNET_DEPLOY="YES",KEYSTORE_ACCOUNT="untrusted")
                        file.write_text(json.dumps(plan))
                        result=subprocess.run([sys.executable,str(script),str(file)],capture_output=True,text=True,timeout=10)
                        self.assertEqual(result.returncode,0,result.stderr)
                        data,end=json.JSONDecoder().raw_decode(result.stdout)
                        self.assertEqual(data,expected)
                        self.assertEqual(result.stdout[end:].strip(),"Validation only; no transaction sent.")
                        plan["nodes"][0]["chain_id"]=1
                        file.write_text(json.dumps(plan))
                        result=subprocess.run([sys.executable,str(script),str(file)],capture_output=True,text=True,timeout=10)
                        self.assertNotEqual(result.returncode,0)


class CastEvidenceTransportTests(TestCase):
    def test_cast_transport_read_only_and_scoped(self):
        import json
        from subprocess import CompletedProcess, TimeoutExpired
        from unittest.mock import patch
        from studio.reactive_cast_rpc import cast_rpc
        from studio.reactive_evidence import RPC_TRANSPORT, rpc
        url="https://rpc.example"
        args=[{"address":"0x"+"11"*20,"topics":["0x"+"22"*32]}]
        with patch("studio.reactive_cast_rpc.subprocess.run",return_value=CompletedProcess([],0,b"[]",b"")) as run:
            token=RPC_TRANSPORT.set(cast_rpc)
            try:
                self.assertEqual(rpc(url,"eth_getLogs",args),[])
                argv=run.call_args.args[0]
                self.assertEqual(argv[:6],["cast","rpc","--rpc-url",url,"--raw","eth_getLogs"])
                self.assertEqual(json.loads(argv[6]),args)
                with self.assertRaises(ValueError):
                    rpc(url,"eth_sendRawTransaction",["0x01"])
                with self.assertRaises(ValueError):
                    rpc("https://rpc.example/?secret=abc","eth_chainId",[])
                self.assertEqual(run.call_count,1)
            finally:
                RPC_TRANSPORT.reset(token)
        self.assertIsNone(RPC_TRANSPORT.get())
        with patch("studio.reactive_cast_rpc.subprocess.run",return_value=CompletedProcess([],1,b"",b"secret")):
            with self.assertRaisesRegex(ValueError,"Cast RPC failed"):
                cast_rpc(url,"eth_chainId",[])
        with patch("studio.reactive_cast_rpc.subprocess.run",side_effect=TimeoutExpired("cast",20)):
            with self.assertRaisesRegex(ValueError,"timed out"):
                cast_rpc(url,"eth_chainId",[])


class TraceWindowTests(TestCase):
    def test_independent_backward_windows(self):
        from unittest.mock import patch
        from studio.reactive_trace import scan_windows
        query={"blocks":500,"end_block":1499}
        pages=[{"from_block":"1000","to_block":"1499","events":[]},
               {"from_block":"500","to_block":"999","events":[{"transaction":"0x"+"1"*64}]}]
        with patch("studio.reactive_trace.scan",side_effect=pages) as scan:
            result=scan_windows("https://rpc.example",query,3)
            self.assertEqual(scan.call_count,2)
            self.assertEqual(scan.call_args.args[1]["end_block"],999)
            self.assertEqual(result["windows_scanned"],2)
            self.assertEqual(result["search_from_block"],"500")
            self.assertEqual(result["search_to_block"],"1499")
            self.assertEqual(result["next_end_block"],"499")
            self.assertEqual(query["end_block"],1499)

    def test_window_budget_and_genesis(self):
        from unittest.mock import patch
        from studio.reactive_trace import scan_windows
        with patch("studio.reactive_trace.scan",return_value={"from_block":"0","to_block":"9","events":[]}) as scan:
            result=scan_windows("https://rpc.example",{"blocks":500,"end_block":9},20)
            self.assertEqual(scan.call_count,1)
            self.assertIsNone(result["next_end_block"])
        with self.assertRaises(ValueError):
            scan_windows("https://rpc.example",{"blocks":500,"end_block":9},21)

    def test_reject_inconsistent_window(self):
        from unittest.mock import patch
        from studio.reactive_trace import scan_windows
        with patch("studio.reactive_trace.scan",return_value={"from_block":"0","to_block":"8","events":[]}):
            with self.assertRaises(ValueError):
                scan_windows("https://rpc.example",{"blocks":500,"end_block":9},2)


class PublishedFirstExecutionTests(TestCase):
    def test_actual_published_snapshot_and_guest_render(self):
        import json
        from pathlib import Path
        from unittest.mock import patch
        from studio.reactive_public_evidence import MANIFEST, summarize
        report_path=Path(__file__).resolve().parents[1]/"docs"/"evidence"/"first-signal-trace.json"
        trace=json.loads(report_path.read_text())
        manifest=json.loads(MANIFEST.read_text())
        result=summarize(manifest)
        self.assertEqual(result["status"],"published_snapshot")
        evidence=result["execution"]
        self.assertTrue(evidence["correlation_verified_in_snapshot"])
        self.assertFalse(evidence["live_rpc_verified"])
        self.assertEqual(evidence["event_id"],trace["event_id"])
        self.assertEqual(evidence["event_id"],"0x5fda43bed4245c47537281df295ef390c9053c636332c848e20130432427842c")
        self.assertEqual(evidence["value_raw"],"150")
        self.assertEqual(evidence["minimum_raw"],"100")
        self.assertEqual(evidence["origin_log_index"],"2")
        self.assertEqual(evidence["wallet"],trace["correlation"]["wallet"])
        for actual,expected in zip(evidence["stages"],trace["stages"],strict=True):
            for key in ("stage","chain_id","transaction","block"):
                self.assertEqual(actual[key],expected[key])
        with patch("studio.reactive_evidence.rpc",side_effect=AssertionError("Public evidence must not query RPC")) as rpc:
            guest=Client()
            self.assertEqual(guest.get(reverse("reactive_public_evidence")).json(),result)
            page=guest.get("/studio/")
            for stage in evidence["stages"]:
                self.assertContains(page,stage["transaction"])
            self.assertContains(page,evidence["event_id"])
            self.assertContains(page,"Matched raw amount: 150")
            rpc.assert_not_called()


class TraceRecoveryGuidanceTests(TestCase):
    def test_missing_window_keeps_successful_stage_pinned(self):
        from studio.reactive_trace_recovery import recovery_guidance
        result=recovery_guidance({"status":"incomplete","stages":[
            {"stage":"origin","status":"success"},
            {"stage":"reaction","status":"success","to_block":"1000","next_end_block":"500"},
            {"stage":"destination","status":"not_found_in_window","to_block":"2000","next_end_block":"1500"}]})
        self.assertEqual(result["previous_windows"],{"reaction_end":"1000","destination_end":"1500"})
        self.assertIn("not proof",result["summary"])

    def test_genesis_ambiguity_and_rpc_error_never_wrap_or_skip(self):
        from studio.reactive_trace_recovery import recovery_guidance
        for status in ("ambiguous","rpc_error","reverted"):
            with self.subTest(status=status):
                report={"status":"incomplete","stages":[{"stage":"reaction","status":status},
                    {"stage":"destination","status":"not_found_in_window","to_block":"500","next_end_block":"0"}]}
                self.assertIsNone(recovery_guidance(report)["previous_windows"])
        report={"status":"incomplete","stages":[{"stage":stage,"status":"not_found_in_window","to_block":"10","next_end_block":None} for stage in ("reaction","destination")]}
        self.assertIsNone(recovery_guidance(report)["previous_windows"])

    def test_distinguish_threshold_and_receipt_mismatch(self):
        from studio.reactive_trace_recovery import recovery_guidance
        for status,phrase in (("below_threshold","No callback is expected"),("mismatch","correlation failed"),("matched","All three receipts correlate")):
            result=recovery_guidance({"status":status,"stages":[]})
            self.assertIn(phrase,result["summary"])
            self.assertIsNone(result["previous_windows"])

    def test_workflow_import_rebuilds_untrusted_metadata(self):
        import json
        url=reverse("reactive_workflow_plans")
        form={"name":"Portable","kind":"signal","wallet":"0x"+"1"*40,"token":"","minimum":"100","sample":"99"}
        original=self.client.post(url,dict(form,action="save")).json()
        plan=dict(original["plan"],live=True,preview={"matched":True,"transactions":["fake"]},deployment={"status":"deployed"})
        response=self.client.post(url,{"action":"import","id":original["id"],"plan":json.dumps(plan)})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json(),original["plan"])
        self.assertEqual(self.client.get(url).json()["drafts"],[original])
        self.assertEqual(Client().get(url).json()["drafts"],[])

    def test_workflow_import_rejects_invalid_inputs(self):
        import json
        url=reverse("reactive_workflow_plans")
        plan={"schema":"reactiveproof.workflow.v1","name":"Portable","kind":"signal","wallet":"0x"+"1"*40,"token":"","minimum":"100","sample":"99"}
        for raw in ("{","[]","x"*32769,json.dumps(dict(plan,schema="unknown")),
                    json.dumps(dict(plan,minimum=100)),json.dumps(dict(plan,minimum=str(2**256))),
                    json.dumps(dict(plan,wallet="0x"+"0"*40)),json.dumps(dict(plan,kind="incoming"))):
            with self.subTest(raw=raw[:80]):
                self.assertEqual(self.client.post(url,{"action":"import","plan":raw}).status_code,400)
        self.assertEqual(self.client.get(url).json()["drafts"],[])
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,{"action":"import","plan":json.dumps(plan)}).status_code,403)

    def test_workflow_comparison_same_sample_and_isolation(self):
        url=reverse("reactive_workflow_plans")
        form={"name":"Baseline","kind":"signal","wallet":"0x"+"1"*40,"minimum":"100","sample":"1"}
        saved=self.client.post(url,dict(form,action="save")).json()
        current=dict(form,minimum="151",sample="150",action="compare",id=saved["id"])
        response=self.client.post(url,current)
        self.assertEqual(response.status_code,200)
        report=response.json()
        self.assertTrue(report["before_matched"])
        self.assertFalse(report["after_matched"])
        self.assertEqual([c["field"] for c in report["changes"]],["minimum","sample"])
        self.assertFalse(report["live"])
        self.assertEqual(report["transactions"],[])
        self.assertEqual(self.client.get(url).json()["drafts"],[saved])
        self.assertEqual(Client().post(url,current).status_code,404)
        self.assertEqual(self.client.post(url,dict(current,minimum=str(2**256))).status_code,400)

    def test_workflow_comparison_trigger_change_and_uint256(self):
        url=reverse("reactive_workflow_plans")
        form={"name":"Baseline","kind":"signal","wallet":"0x"+"1"*40,"minimum":str(2**256-1),"sample":"0"}
        saved=self.client.post(url,dict(form,action="save")).json()
        report=self.client.post(url,dict(form,action="compare",id=saved["id"],wallet="0x"+"2"*40,sample=str(2**256-1))).json()
        self.assertTrue(report["trigger_changed"])
        self.assertTrue(report["before_matched"])
        self.assertTrue(report["after_matched"])
