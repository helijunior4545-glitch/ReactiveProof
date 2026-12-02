from django.test import SimpleTestCase

class ReactiveUITests(SimpleTestCase):
    def test_landing(self):
        response = self.client.get("/")
        self.assertContains(response, "Define once.")
        self.assertContains(response, "LIVE NETWORK NOT CONNECTED")
    def test_studio(self):
        response = self.client.get("/studio/")
        self.assertContains(response, "Simulation only")
        self.assertContains(response, "Export simulation JSON")

    def test_builder_controls(self):
        response = self.client.get("/studio/")
        self.assertContains(response, 'id="preset"')
        self.assertContains(response, 'id="save-draft"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'data-templates-url="/studio/api/templates/"')
        self.assertContains(response, 'data-rules-url="/studio/api/rules/"')

    def test_unified_workbench(self):
        response=self.client.get("/")
        self.assertContains(response,'href="/studio/"')
        self.assertContains(response,"Open workbench")
        self.assertNotContains(response,'href="/studio/wallet-watch/"')
        response=self.client.get("/studio/")
        for panel in ("build","events","evidence","manage"):
            self.assertContains(response,'data-wb-panel="'+panel+'"',count=1)
        self.assertContains(response,'id="wf-form"',count=1)
        self.assertContains(response,'id="wf-example"',count=1)
        self.assertContains(response,"Operator sign in")
        self.assertNotContains(response,'id="event-query"')
        self.assertNotContains(response,'id="receipt-inspector"')

    def test_judge_shortcut_and_collapsed_advanced_tools(self):
        response=self.client.get("/studio/")
        for control in ("wf-quick-preview","legacy-builder","local-cli-deployment","proof-verification-scope"):
            self.assertContains(response,'id="'+control+'"',count=1)
        self.assertContains(response,"Run Signal example")
        self.assertContains(response,"Advanced: Local CLI Deployment")

    def test_catalog_in_primary_workbench(self):
        response=self.client.get("/studio/")
        for item in ("deposit","outgoing","signal"):
            self.assertContains(response,'data-template-id="'+item+'"',count=1)
        self.assertContains(response,"What do you want to automate?")
        self.assertContains(response,'id="wf-boundaries"',count=1)
        self.assertContains(response,"Templates create editable drafts only")

    def test_public_evidence_empty_by_default(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        with TemporaryDirectory() as directory:
            manifest=Path(directory)/"public_execution.json"
            manifest.write_text('{"schema":"reactiveproof.public-execution.v1","execution":null}')
            with patch("studio.reactive_public_evidence.MANIFEST",manifest):
                self.assertContains(self.client.get("/studio/"),"No real execution evidence published yet.")
                self.assertNotContains(self.client.get("/"),"One event. Three chains.")
                self.assertNotContains(self.client.get("/studio/"),'id="wf-proof-example"')
                result=self.client.get("/studio/api/public-evidence/").json()
                self.assertEqual(result["status"],"not_published")
                self.assertIsNone(result["execution"])

    def test_published_execution_entry_points(self):
        from unittest.mock import patch
        with patch("studio.reactive_evidence.rpc",side_effect=AssertionError("Guest views must not query RPC")) as rpc:
            landing=self.client.get("/")
            self.assertContains(landing,"One event. Three chains.")
            self.assertContains(landing,'href="/studio/#verify"')
            page=self.client.get("/studio/")
            self.assertContains(page,"Correlation verified in snapshot")
            self.assertContains(page,"3/3 receipts matched")
            self.assertContains(page,"Recorded raw value")
            self.assertContains(page,'<dd class="accent">150</dd>',html=True)
            self.assertContains(page,"https://sepolia.basescan.org/tx/0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e")
            self.assertContains(page,"https://sepolia.uniscan.xyz/tx/0xaad2eb1bf28b537a379fac8e405c2b76021392ab086c76732f68b20d2ae0c885")
            self.assertNotContains(page,'id="trace-discovery"')
            rpc.assert_not_called()

    def test_archived_rule_is_available_without_sign_in(self):
        response=self.client.get("/studio/")
        self.assertContains(response,'id="wf-proof-example"',count=1)
        self.assertContains(response,'data-wallet="0x5dae99038d9bc99448a9f4f5478a88153833b3e7"')
        self.assertContains(response,'data-minimum="100"')
        self.assertContains(response,'data-sample="150"')
        self.assertContains(response,"This is not your wallet, a transaction replay or an activation.")

    def test_local_handoff_initially_locked(self):
        response=self.client.get("/studio/")
        self.assertContains(response,'id="wf-prepare" disabled',count=1)
        self.assertContains(response,'id="handoff-details" hidden',count=1)
        self.assertContains(response,'id="handoff-export" disabled',count=1)
        self.assertContains(response,'python3 omni/scripts/import_workflow.py')
        self.assertNotContains(response,'name="private_key"')


    def test_public_portable_evidence_downloads(self):
        import hashlib
        import json
        from unittest.mock import patch
        from studio.reactive_public_evidence import summarize, read_manifest
        with patch("studio.reactive_evidence.rpc",side_effect=AssertionError("Exports must not query RPC")) as rpc:
            archive=self.client.get("/studio/evidence/receipts.json")
            report=self.client.get("/studio/evidence/report.md")
            self.assertEqual(archive.status_code,200)
            self.assertEqual(report.status_code,200)
            self.assertEqual(archive["Content-Disposition"],'attachment; filename="reactiveproof-receipts.json"')
            self.assertEqual(report["Content-Disposition"],'attachment; filename="reactiveproof-execution-report.md"')
            self.assertEqual(summarize(json.loads(archive.content)),summarize(read_manifest()))
            self.assertContains(report,hashlib.sha256(archive.content).hexdigest())
            self.assertContains(report,"3/3 receipts matched")
            self.assertContains(report,"Matched raw amount: 150")
            self.assertContains(report,"not a live RPC check")
            self.assertContains(report,"not a digital signature")
            self.assertContains(self.client.get("/studio/"),'href="/studio/evidence/report.md"')
            self.assertEqual(self.client.post("/studio/evidence/receipts.json").status_code,405)
            rpc.assert_not_called()

    def test_public_export_rejects_missing_or_corrupt_evidence(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from studio.reactive_public_evidence import read_manifest
        manifest=read_manifest()
        with TemporaryDirectory() as directory:
            file=Path(directory)/"snapshot.json"
            with patch("studio.reactive_public_evidence.MANIFEST",file):
                for content,code in (('{"schema":"reactiveproof.public-execution.v1","execution":null}',404),("invalid JSON",503)):
                    file.write_text(content)
                    for path in ("/studio/evidence/report.md","/studio/evidence/receipts.json"):
                        response=self.client.get(path)
                        self.assertEqual(response.status_code,code)
                        self.assertNotIn("Content-Disposition",response)
                manifest["execution"]["receipts"]["destination"]["logs"][0]["data"]="0x"+"0"*128
                file.write_text(json.dumps(manifest))
                self.assertEqual(self.client.get("/studio/evidence/report.md").status_code,503)
                self.assertEqual(self.client.get("/studio/evidence/receipts.json").status_code,503)

    def test_public_archive_drops_extra_metadata(self):
        import json
        from studio.reactive_public_evidence import read_manifest
        from studio.reactive_evidence_export import export_bundle
        manifest=read_manifest()
        manifest["private_metadata"]="not-public"
        manifest["execution"]["plan"]["rpc_secret"]="not-public"
        manifest["execution"]["receipts"]["origin"]["extra"]="not-public"
        archive,report=export_bundle(manifest)
        self.assertNotIn(b"not-public",archive)
        self.assertNotIn(b"not-public",report)
        self.assertEqual(json.loads(archive)["schema"],"reactiveproof.public-execution.v1")

    def test_landing_interactive_demo_is_public(self):
        response=self.client.get("/")
        for control in ("demo-sample","demo-threshold","demo-reset","demo-verdict"):
            self.assertContains(response,'id="'+control+'"',count=1)
        self.assertContains(response,"SIMULATION ONLY")
        self.assertContains(response,"No transaction submitted.")

    def test_guided_entry_controls(self):
        self.assertContains(self.client.get("/"),'id="demo-continue"',count=1)
        response=self.client.get("/studio/")
        self.assertContains(response,'id="wf-guided"',count=1)
        self.assertContains(response,'id="wf-guided-result"',count=1)

    def test_public_evidence_outcome_and_disclosure(self):
        response=self.client.get("/studio/")
        self.assertContains(response,'class="execution-story"')
        self.assertContains(response,"One event. One correlated alert.")
        self.assertContains(response,'class="receipt-details"',count=3)
        self.assertContains(response,'class="correlation-details"',count=1)
        self.assertContains(response,"Alert recorded")
        self.assertContains(response,"not a live RPC check")

    def test_release_marker(self):
        for path in ("/","/studio/"):
            self.assertContains(self.client.get(path),'<meta name="reactiveproof-release" content="10.0.0">',count=1)

    def test_workspace_identity_and_inline_preview(self):
        for path in ("/","/studio/"):
            self.assertContains(self.client.get(path),'rel="icon" type="image/svg+xml"',count=1)
        response=self.client.get("/studio/")
        self.assertContains(response,'id="wf-inline-preview"',count=1)
        self.assertContains(response,'class="wb-layout"',count=1)
