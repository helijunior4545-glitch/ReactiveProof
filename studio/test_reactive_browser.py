"""Chromium acceptance tests; actual Django HTTP/CSRF, mocked external RPC only."""
import json
from pathlib import Path
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright, expect
from studio.reactive_correlation import topic, word, keccak

class WorkbenchBrowserTests(StaticLiveServerTestCase):
    def setUp(self):
        # ORM setup must happen before Playwright starts its synchronous API loop.
        if self._testMethodName=="test_operator_event_to_trace_with_mocked_rpc":
            self.operator=get_user_model().objects.create_user(
                username="browser-operator",password="browser-local-test-password",is_staff=True)
        self.playwright=sync_playwright().start()
        self.addCleanup(self.playwright.stop)
        self.browser=self.playwright.chromium.launch(headless=True)
        self.addCleanup(self.browser.close)
        self.context=self.browser.new_context(viewport={"width":1280,"height":900},accept_downloads=True)
        self.addCleanup(self.context.close)
        self.page=self.context.new_page()
        self.page.set_default_timeout(10000)
        self.errors=[]
        self.page.on("pageerror",lambda error:self.errors.append(str(error)))
        # Django LiveServer shares the in-memory SQLite connection across threads.
        # Wait for initial workbench requests before interacting with operator forms.

    def session_drafts(self,page):
        # Exercise the browser's actual cookie handling and same-origin fetch,
        # rather than the separate Playwright APIRequestContext transport.
        result=page.evaluate("""async () => {
            const url=document.querySelector('#wf-form').dataset.url;
            const response=await fetch(url,{credentials:'same-origin',cache:'no-store'});
            return {status:response.status,body:await response.json()};
        }""")
        self.assertEqual(result["status"],200)
        return result["body"]["drafts"]

    def assert_no_errors(self):
        self.assertEqual(self.errors,[])

    def open_workbench(self):
        self.page.goto(self.live_server_url+"/")
        self.page.locator("#hero-workbench").click()
        expect(self.page).to_have_url(self.live_server_url+"/studio/")
        expect(self.page.locator("#wf-form")).to_be_visible()

    def preview(self,matched=True):
        self.page.locator("#wf-form button[type=submit]").click()
        expect(self.page.locator("#wf-status")).to_have_text("Condition matched" if matched else "Condition not matched")
        expect(self.page.locator("#wf-boundaries")).to_be_visible()

    def test_quick_signal_preview_and_progressive_deployment(self):
        page=self.page
        for width,height in ((1366,768),(390,844)):
            page.set_viewport_size({"width":width,"height":height})
            page.goto(self.live_server_url+"/studio/")
            expect(page.locator("#wf-quick-preview")).to_be_visible()
            page.locator("#wf-quick-preview").click()
            expect(page.locator("#wf-status")).to_have_text("Condition matched")
            expect(page.locator("#wf-form [name=kind]")).to_have_value("signal")
            expect(page.locator("#wf-form [name=wallet]")).to_have_value("0x"+"11"*20)
            expect(page.locator("#wf-form")).to_have_attribute("aria-busy","false")
            expect(page.locator("#wf-prepare")).to_be_enabled()
            page.locator(".wb-public-status [data-wb-link=evidence]").click()
            expect(page.locator(".execution-count")).to_contain_text("3/3")
            expect(page.locator("#proof-verification-scope")).not_to_have_attribute("open","")
            page.locator("#proof-verification-scope summary").click()
            expect(page.locator("#proof-verification-scope .proof-caption")).to_be_visible()
            page.locator(".wb-tabs [data-wb-link=manage]").click()
            expect(page.locator("#origin-deploy")).to_be_visible()
            expect(page.locator("#handoff-details")).to_be_hidden()
            expect(page.locator("#builder")).to_be_hidden()
            expect(page.locator("#origin-send")).to_be_disabled()
            page.locator("#local-cli-deployment summary").click()
            expect(page.locator("#handoff-example-warning")).to_be_visible()
            page.locator("#legacy-builder summary").click()
            expect(page.locator("#builder")).to_be_visible()
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),width+2)
            self.assertEqual(self.session_drafts(page),[])
        self.assert_no_errors()

    def test_signal_example_confirmation_preserves_edits_until_accepted(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(self.live_server_url + "/studio/")
        name = page.locator('#wf-form [name="name"]')
        name.fill("My edited workflow")
        quick = page.get_by_role("button", name="Run Signal example")
        dialog = page.get_by_role("dialog", name="Run the Signal example?")
        keep_editing = dialog.get_by_role("button", name="Keep editing")

        quick.click()
        expect(keep_editing).to_be_focused()
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 392)
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(quick).to_be_focused()
        expect(name).to_have_value("My edited workflow")

        quick.click()
        keep_editing.click()
        expect(dialog).to_be_hidden()
        expect(name).to_have_value("My edited workflow")

        quick.click()
        dialog.get_by_role("button", name="Run example", exact=True).click()
        expect(dialog).to_be_hidden()
        expect(name).to_have_value("Example Signal simulation")
        expect(page.locator("#wf-status")).to_have_text("Condition matched")
        expect(page.locator("#wf-status")).to_be_focused()
        self.assert_no_errors()

    def test_guest_preview_export_and_drafts(self):
        self.open_workbench()
        page=self.page
        expect(page.locator('[data-template-id="deposit"]')).to_be_hidden()
        page.locator(".template-drawer summary").click()
        expect(page.locator('[data-template-id="deposit"]')).to_be_visible()
        page.locator('[data-template-id="deposit"]').click()
        expect(page.locator('#wf-form [name=kind]')).to_have_value("incoming")
        expect(page.locator('#wf-form [name=wallet]')).to_have_value("")
        page.locator("#wf-example").click()
        self.preview()
        expect(page.locator(".boundary-card")).to_have_count(3)
        expect(page.locator(".boundary-card").nth(0)).to_contain_text("Would not trigger")
        expect(page.locator(".boundary-card").nth(1)).to_contain_text("Would trigger")
        page.locator('#wf-form [data-node="condition"]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        expect(page.locator("#wf-export")).to_be_disabled()
        self.preview(False)
        with page.expect_download() as download:
            page.locator("#wf-export").click()
        plan=json.loads(Path(download.value.path()).read_text())
        self.assertFalse(plan["live"])
        self.assertEqual(plan["preview"]["transactions"],[])
        self.assertEqual(plan["deployment"]["environment"]["THRESHOLD"],"151")
        with page.expect_response(lambda r:r.url.endswith("/studio/api/workflows/") and r.request.method=="POST") as saved:
            page.locator("#wf-save").click()
        self.assertEqual(saved.value.status,201)
        expect(page.locator("#wf-status")).to_have_text("Draft saved · Condition not matched")
        expect(page.locator("#wf-drafts .library-item")).to_have_count(1)
        expect(page.locator("#wf-save")).to_be_enabled()
        page.reload()
        expect(page.locator("#wf-drafts .library-item")).to_have_count(1)
        self.assertEqual(len(self.session_drafts(page)),1,"Server lost the saved session draft after reload")
        page.locator("#wf-drafts .library-item").click()
        expect(page.locator('#wf-form [name=minimum]')).to_have_value("151")
        other=self.browser.new_context()
        try:
            isolated=other.new_page()
            isolated.goto(self.live_server_url+"/studio/")
            # An empty draft container has zero height. Assert readiness, not geometry.
            expect(isolated.locator("#wf-drafts")).to_have_attribute("data-state","ready")
            self.assertEqual(self.session_drafts(isolated),[])
            expect(isolated.locator("#wf-drafts .library-item")).to_have_count(0)
            self.assertEqual(len(self.session_drafts(page)),1)
        finally:
            other.close()
        page.once("dialog",lambda dialog:dialog.accept())
        page.locator("#wf-drafts .draft-delete").click()
        expect(page.locator("#wf-drafts .library-item")).to_have_count(0)
        expect(page.locator("#wf-save")).to_be_enabled()
        self.assertEqual(self.session_drafts(page),[])
        self.assert_no_errors()

    def test_mobile_tabs_and_guest_boundaries(self):
        self.page.set_viewport_size({"width":390,"height":844})
        self.open_workbench()
        page=self.page
        for key,fragment in (("events","events"),("evidence","verify"),("manage","manage"),("build","build")):
            page.locator('.wb-tabs [data-wb-link="'+key+'"]').click()
            expect(page).to_have_url(self.live_server_url+"/studio/#"+fragment)
            expect(page.locator('[data-wb-panel="'+key+'"]')).to_be_visible()
            expect(page.locator('[data-wb-panel]:not([hidden])')).to_have_count(1)
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        page.go_back()
        expect(page.locator('[data-wb-panel="manage"]')).to_be_visible()
        page.locator('.wb-tabs [data-wb-link="evidence"]').click()
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            manifest=Path(directory)/"public_execution.json"
            manifest.write_text('{"schema":"reactiveproof.public-execution.v1","execution":null}')
            with patch("studio.reactive_public_evidence.MANIFEST",manifest):
                page.reload()
                expect(page.get_by_text("No real execution evidence published yet.")).to_be_visible()
        expect(page.locator("#trace-discovery")).to_have_count(0)
        self.assertEqual(page.request.post(self.live_server_url+"/studio/api/discover-trace/",data={}).status,403)
        self.assert_no_errors()

    def test_operator_event_to_trace_with_mocked_rpc(self):
        user=self.operator
        page=self.page
        page.goto(self.live_server_url+"/studio/login/?next=/studio/")
        page.locator('[name=username]').fill(user.username)
        page.locator('[name=password]').fill("browser-local-test-password")
        page.locator('form button[type=submit], form button:not([type])').click()
        expect(page).to_have_url(self.live_server_url+"/studio/")
        page.wait_for_load_state("networkidle")
        expect(page.locator("#wf-drafts")).to_have_attribute("data-state","ready")
        wallet="0x"+"4"*40
        origin="0x"+"1"*40
        reactor="0x"+"2"*40
        dest="0x"+"3"*40
        tx="0x"+"1"*64
        event_id="0x"+keccak(word(84532)+word(int(origin,16))+bytes.fromhex(tx[2:])+word(3)).hex()
        padded="0x"+wallet[2:].zfill(64)
        log={"address":origin,"topics":[topic("Signal(address,uint256,uint256)"),padded,"0x"+word(1).hex()],
             "data":"0x"+word(100).hex(),"logIndex":"0x3","blockNumber":"0x10","blockHash":"0x"+"9"*64,"transactionHash":tx}
        receipt={"status":"0x1","transactionHash":tx,"blockNumber":"0x10","logs":[log]}
        env={"REACTIVE_ORIGIN_RPC":"https://rpc.example","REACTIVE_OMNI_RPC":"https://rpc.example","REACTIVE_DESTINATION_RPC":"https://rpc.example"}
        with patch.dict("os.environ",env),patch("studio.reactive_events.rpc",side_effect=[hex(84532),"0x10",[log]]):
            page.locator('.wb-tabs [data-wb-link="events"]').click()
            form=page.locator("#event-query")
            form.locator('[name=contract]').fill(origin)
            form.locator('[name=wallet]').fill(wallet)
            # Capture HTTP status independently of the response body/CDP lifetime.
            with page.expect_response(lambda r:r.url.endswith("/studio/api/events/") and r.request.method=="POST") as scan_response:
                form.locator('button[type=submit]').click()
            self.assertEqual(scan_response.value.status,200)
            expect(page.locator("#event-status")).to_have_text("1 matching events")
            page.get_by_role("button",name="Trace this event").click()
        expect(page.locator("#trace-discovery")).to_be_visible()
        trace=page.locator("#trace-discovery")
        expect(trace.locator('[name=origin]')).to_have_value(tx)
        expect(trace.locator('[name=log_index]')).to_have_value("3")
        trace.locator('[name=reaction_contract]').fill(reactor)
        trace.locator('[name=destination_contract]').fill(dest)
        with patch.dict("os.environ",env),patch("studio.reactive_evidence.rpc",side_effect=[hex(84532),receipt]),patch("studio.reactive_events.rpc",side_effect=[hex(5318007),"0x400",[],hex(1301),"0x500",[]]):
            with page.expect_response(lambda r:r.url.endswith("/studio/api/discover-trace/") and r.request.method=="POST") as trace_response:
                trace.locator('button[type=submit]').click()
            self.assertEqual(trace_response.value.status,200)
            expect(page.locator("#trace-discovery-status")).to_have_text("Trace incomplete")
        expect(page.locator("#trace-discovery-results")).to_contain_text(event_id)
        expect(page.locator('#trace-discovery-results [data-status=not_found_in_window]')).to_have_count(2)
        expect(page.locator("#trace-discovery-export")).to_be_enabled()
        expect(page.locator("#trace-recovery-summary")).to_contain_text("not proof")
        expect(page.locator("#trace-previous")).to_be_enabled()
        page.locator("#trace-previous").click()
        expect(trace.locator('[name=reaction_end]')).to_have_value("524")
        expect(trace.locator('[name=destination_end]')).to_have_value("780")
        expect(page.locator("#trace-discovery-status")).to_have_text("Earlier windows prepared — run trace again")
        expect(page.locator("#trace-discovery-export")).to_be_disabled()
        expect(page.locator("#trace-previous")).to_be_disabled()
        expect(page.locator("#trace-previous-note")).to_be_visible()
        self.assert_no_errors()

    def test_public_proof_path_mobile(self):
        page=self.page
        page.set_viewport_size({"width":390,"height":844})
        page.goto(self.live_server_url+"/")
        expect(page.locator(".proof-summary")).to_be_visible()
        page.locator(".proof-summary a").click()
        expect(page).to_have_url(self.live_server_url+"/studio/#verify")
        expect(page.locator(".public-execution")).to_be_visible()
        expect(page.locator(".public-execution .trace-stage")).to_have_count(3)
        expect(page.locator(".proof-result")).to_contain_text("3/3 receipts matched")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        expect(page.locator("#trace-discovery")).to_have_count(0)
        self.assert_no_errors()

    def test_guest_load_archived_rule_and_export_simulation(self):
        page=self.page
        page.goto(self.live_server_url+"/studio/#verify")
        page.locator("#wf-proof-example").click()
        expect(page).to_have_url(self.live_server_url+"/studio/#build")
        expect(page.locator("#wf-status")).to_have_text("Archived rule loaded — simulation only")
        form=page.locator("#wf-form")
        expect(form.locator("[name=wallet]")).to_have_value("0x5dae99038d9bc99448a9f4f5478a88153833b3e7")
        expect(form.locator("[name=minimum]")).to_have_value("100")
        expect(form.locator("[name=sample]")).to_have_value("150")
        expect(form.locator("[name=kind]")).to_have_value("signal")
        self.assertEqual(self.session_drafts(page),[])
        self.preview()
        with page.expect_download() as download:
            page.locator("#wf-export").click()
        plan=json.loads(Path(download.value.path()).read_text())
        self.assertFalse(plan["live"])
        self.assertEqual(plan["deployment"]["status"],"not_deployed")
        self.assertEqual(plan["preview"]["transactions"],[])
        self.assertEqual(plan["minimum"],"100")
        self.assertEqual(plan["sample"],"150")
        page.locator('.wb-tabs [data-wb-link="evidence"]').click()
        page.once("dialog",lambda dialog:dialog.dismiss())
        page.locator("#wf-proof-example").click()
        expect(page).to_have_url(self.live_server_url+"/studio/#verify")
        self.assertEqual(self.session_drafts(page),[])
        self.assert_no_errors()

    def test_local_handoff_validated_plan_and_invalidation(self):
        page=self.page
        page.set_viewport_size({"width":390,"height":844})
        self.open_workbench()
        expect(page.locator("#wf-prepare")).to_be_disabled()
        page.locator("#wf-example").click()
        self.preview()
        expect(page.locator("#wf-prepare")).to_be_enabled()
        page.locator("#wf-prepare").click()
        expect(page).to_have_url(self.live_server_url+"/studio/#manage")
        expect(page.locator("#handoff-details")).to_be_visible()
        expect(page.locator("#handoff-wallet")).to_have_text("0x"+"11"*20)
        expect(page.locator("#handoff-token")).to_have_text("0x"+"22"*20)
        expect(page.locator("#handoff-minimum")).to_have_text("100")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        with page.expect_download() as download:
            page.locator("#handoff-export").click()
        plan=json.loads(Path(download.value.path()).read_text())
        self.assertEqual(plan["deployment"]["status"],"not_deployed")
        self.assertFalse(plan["live"])
        self.assertEqual(plan["preview"]["transactions"],[])
        self.assertEqual(plan["deployment"]["environment"]["TRANSFER_DIRECTION"],"incoming")
        page.locator('.wb-tabs [data-wb-link="build"]').click()
        page.locator('#wf-form [data-node="condition"]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        expect(page.locator("#wf-prepare")).to_be_disabled()
        page.locator('.wb-tabs [data-wb-link="manage"]').click()
        expect(page.locator("#handoff-details")).to_be_hidden()
        expect(page.locator("#handoff-export")).to_be_disabled()
        self.assert_no_errors()


    def test_guest_downloads_portable_execution_evidence(self):
        import hashlib
        page=self.page
        page.goto(self.live_server_url+"/studio/#verify")
        with page.expect_download() as receipt_download:
            page.get_by_role("link",name="Download receipt archive").click()
        archive=Path(receipt_download.value.path()).read_bytes()
        self.assertEqual(receipt_download.value.suggested_filename,"reactiveproof-receipts.json")
        self.assertEqual(json.loads(archive)["execution"]["plan"]["minimum"],"100")
        with page.expect_download() as report_download:
            page.get_by_role("link",name="Download execution report").click()
        report=Path(report_download.value.path()).read_text()
        self.assertIn(hashlib.sha256(archive).hexdigest(),report)
        self.assertIn("3/3 receipts matched",report)
        self.assertIn("Matched raw amount: 150",report)
        self.assert_no_errors()

    def test_guest_import_export_roundtrip(self):
        self.open_workbench()
        page=self.page
        page.locator("#wf-example").click()
        self.preview()
        with page.expect_download() as download:
            page.locator("#wf-export").click()
        plan=json.loads(Path(download.value.path()).read_text())
        page.locator("#wf-save").click()
        expect(page.locator("#wf-drafts .library-item")).to_have_count(1)
        expect(page.locator("#wf-save")).to_be_enabled()
        page.once("dialog",lambda dialog:dialog.accept())
        page.locator("#wf-import-file").set_input_files({"name":"plan.json","mimeType":"application/json","buffer":json.dumps(dict(plan,live=True)).encode()})
        expect(page.locator("#wf-status")).to_have_text("Imported workflow — run preview")
        expect(page.locator("#wf-export")).to_be_disabled()
        self.assertEqual(len(self.session_drafts(page)),1)
        self.preview()
        page.locator("#wf-save").click()
        expect(page.locator("#wf-drafts .library-item")).to_have_count(2)
        expect(page.locator("#wf-save")).to_be_enabled()
        self.assertEqual(len(self.session_drafts(page)),2)
        self.assert_no_errors()

    def test_guest_compare_saved_baseline(self):
        self.open_workbench()
        page=self.page
        page.locator("#wf-example").click()
        page.locator("#wf-save").click()
        expect(page.locator("#wf-drafts .library-item")).to_have_count(1)
        expect(page.locator("#wf-save")).to_be_enabled()
        page.locator(".workflow-advanced summary").click()
        page.locator("#wf-baseline").select_option(label="Example wallet alert")
        page.locator('#wf-form [data-node="condition"]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        page.locator("#wf-compare").click()
        expect(page.locator("#wf-compare-results")).to_contain_text("would trigger → would not trigger")
        expect(page.locator("#wf-compare-results")).to_contain_text("minimum: 100 → 151")
        self.assertEqual(self.session_drafts(page)[0]["plan"]["minimum"],"100")
        page.locator('#wf-form [name=minimum]').fill("152")
        expect(page.locator("#wf-compare-results")).to_be_empty()
        self.assert_no_errors()

    def test_landing_demo_threshold_and_reset(self):
        page=self.page
        page.set_viewport_size({"width":390,"height":844})
        page.goto(self.live_server_url+"/")
        requests=[]
        page.on("request",lambda req:requests.append(req.url))
        expect(page.locator("#demo-verdict")).to_have_text("Automation would trigger.")
        slider=page.locator("#demo-threshold")
        slider.focus()
        slider.press("End")
        expect(page.locator("#demo-action")).to_have_text("No callback")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would not trigger.")
        page.locator("#demo-sample").focus()
        page.locator("#demo-sample").press("End")
        expect(page.locator("#demo-expression")).to_have_text("300 ≥ 300")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would trigger.")
        page.locator("#demo-reset").click()
        expect(page.locator("#demo-expression")).to_have_text("150 ≥ 100")
        self.assertEqual(requests,[])
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        expect(page.locator(".proof-summary")).to_be_visible()
        self.assert_no_errors()

    def test_landing_to_guided_workbench_preserves_values(self):
        page=self.page
        page.goto(self.live_server_url+"/")
        page.locator("#demo-threshold").focus()
        page.locator("#demo-threshold").press("End")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would not trigger.")
        page.locator("#demo-continue").click()
        expect(page.locator("#wf-guided")).to_be_visible()
        expect(page.locator("#wf-status")).to_have_text("Condition not matched")
        expect(page.locator('#wf-form [name=minimum]')).to_have_value("300")
        expect(page.locator('#wf-form [name=sample]')).to_have_value("150")
        expect(page.locator('#wf-form [name=kind]')).to_have_value("signal")
        expect(page.locator("#wf-export")).to_be_enabled()
        self.assertEqual(self.session_drafts(page),[])
        page.locator("#wf-guided-result").click()
        expect(page.locator("#wf-status")).to_be_focused()
        with page.expect_download() as download:
            page.locator("#wf-export").click()
        plan=json.loads(Path(download.value.path()).read_text())
        self.assertFalse(plan["live"])
        self.assertEqual(plan["preview"]["transactions"],[])
        page.locator('#wf-form [name=minimum]').fill("100")
        expect(page.locator("#wf-guided")).to_be_hidden()
        self.preview()
        self.assert_no_errors()

    def test_guided_entry_rejects_invalid_values(self):
        page=self.page
        for query in ("demo=signal&sample=301&minimum=100","demo=signal&sample=150&minimum=-1","demo=signal&sample=150&sample=1&minimum=100"):
            page.goto(self.live_server_url+"/studio/?"+query+"#build")
            expect(page.locator("#wf-guided")).to_be_hidden()
            expect(page.locator('#wf-form [name=wallet]')).to_have_value("")
            expect(page.locator("#wf-export")).to_be_disabled()
        self.assert_no_errors()

    def test_public_evidence_progressive_disclosure(self):
        page=self.page
        page.set_viewport_size({"width":390,"height":844})
        page.goto(self.live_server_url+"/studio/#verify")
        expect(page.locator(".execution-story")).to_be_visible()
        expect(page.locator(".execution-count")).to_contain_text("3/3")
        expect(page.locator(".execution-values")).to_contain_text("150")
        details=page.locator(".public-execution .receipt-details").first
        expect(details.locator("code").first).to_be_hidden()
        details.locator("summary").click()
        expect(details.locator("code").first).to_be_visible()
        expect(details.locator("code").nth(1)).to_contain_text("0x048c3e027f2c849e52ee816ba560dd43fa3efba9107a809060dc33e77c0cb52e")
        correlation=page.locator(".correlation-details")
        expect(correlation.locator("code").first).to_be_hidden()
        correlation.locator("summary").click()
        expect(correlation.locator("code").first).to_be_visible()
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        self.assert_no_errors()

    def test_refined_controls_keyboard_and_reduced_motion(self):
        page=self.page
        page.emulate_media(reduced_motion="reduce")
        page.set_viewport_size({"width":390,"height":844})
        page.goto(self.live_server_url+"/")
        expect(page.locator("#hero-workbench")).to_have_count(1)
        expect(page.locator("#demo-continue")).to_have_count(1)
        slider=page.locator("#demo-threshold")
        slider.focus()
        slider.press("End")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would not trigger.")
        self.assertEqual(page.locator("#demo-verdict").evaluate("(el) => getComputedStyle(el).transitionDuration"),"0s")
        page.locator("#hero-workbench").click()
        expect(page.locator("#wf-form")).to_be_visible()
        page.locator("#wf-example").click()
        self.preview()
        expect(page.locator("#wf-form")).to_have_attribute("aria-busy","false")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        self.assert_no_errors()

    def exercise_judge_journey(self, width, height):
        import hashlib
        from urllib.parse import urlsplit
        page=self.page
        page.set_viewport_size({"width":width,"height":height})
        requests=[]
        page.on("request",lambda req:requests.append((req.method,req.url,req.post_data)))
        page.goto(self.live_server_url+"/")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would trigger.")
        page.locator("#demo-threshold").focus()
        page.locator("#demo-threshold").press("End")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would not trigger.")
        page.locator("#demo-continue").click()
        expect(page.locator("#wf-status")).to_have_text("Condition not matched")
        expect(page.locator("#wf-form [name=minimum]")).to_have_value("300")
        expect(page.locator("#wf-form [name=sample]")).to_have_value("150")
        expect(page.locator("#wf-form")).to_have_attribute("aria-busy","false")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),width+2)
        page.locator("#wf-guided-result").click()
        expect(page.locator("#wf-status")).to_be_focused()
        with page.expect_download() as exported:
            page.locator("#wf-export").click()
        plan=json.loads(Path(exported.value.path()).read_text())
        self.assertFalse(plan["live"])
        self.assertFalse(plan["preview"]["matched"])
        self.assertEqual(plan["preview"]["transactions"],[])
        self.assertEqual(plan["deployment"]["status"],"not_deployed")
        page.locator("#wf-form [name=minimum]").fill("100")
        self.preview()
        page.locator('.wb-tabs [data-wb-link="evidence"]').click()
        expect(page).to_have_url(self.live_server_url+"/studio/#verify")
        expect(page.locator(".execution-count")).to_contain_text("3/3")
        expect(page.locator(".public-execution .trace-stage")).to_have_count(3)
        expect(page.locator(".execution-values")).to_contain_text("150")
        for stage in page.locator(".public-execution .trace-stage").all():
            stage.locator("summary").click()
            expect(stage.locator("code").nth(1)).to_be_visible()
            self.assertRegex(stage.locator("code").nth(1).inner_text(),r"^0x[0-9a-f]{64}$")
        page.locator(".correlation-details summary").click()
        expect(page.locator(".correlation-details .trace-id")).to_be_visible()
        with page.expect_download() as receipt:
            page.get_by_role("link",name="Download receipt archive").click()
        archive=Path(receipt.value.path()).read_bytes()
        with page.expect_download() as report:
            page.get_by_role("link",name="Download execution report").click()
        report_text=Path(report.value.path()).read_text()
        self.assertIn(hashlib.sha256(archive).hexdigest(),report_text)
        self.assertIn("3/3 receipts matched",report_text)
        self.assertEqual(self.session_drafts(page),[])
        expect(page.locator("#trace-discovery")).to_have_count(0)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),width+2)
        origin=urlsplit(self.live_server_url).netloc
        self.assertTrue(all(urlsplit(url).netloc==origin for _,url,_ in requests),requests)
        posts=[(urlsplit(url).path,body) for method,url,body in requests if method=="POST"]
        self.assertEqual(len(posts),2,posts)
        for path,body in posts:
            self.assertEqual(path,"/studio/api/workflows/")
            self.assertIn("preview",body)
        self.assert_no_errors()

    def test_judge_journey_desktop(self):
        self.exercise_judge_journey(1440,900)

    def test_judge_journey_mobile(self):
        self.exercise_judge_journey(390,844)

    def test_workspace_inline_preview_and_favicon(self):
        page=self.page
        page.set_viewport_size({"width":1440,"height":900})
        page.goto(self.live_server_url+"/studio/")
        icon=page.locator('link[rel=icon]').get_attribute("href")
        response=page.request.get(self.live_server_url+icon) if icon.startswith("/") else page.request.get(icon)
        self.assertTrue(response.ok)
        self.assertIn('viewBox="0 0 64 64"',response.text())
        page.locator("#wf-example").click()
        self.preview()
        expect(page.locator("#wf-inline-verdict")).to_have_text("Condition matched")
        expect(page.locator("#wf-inline-preview")).to_have_attribute("data-state","matched")
        page.locator('#wf-form [data-node="condition"]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        expect(page.locator("#wf-inline-verdict")).to_have_text("Awaiting preview")
        self.preview(False)
        expect(page.locator("#wf-inline-verdict")).to_have_text("Condition not matched")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),1442)
        self.assert_no_errors()

    def test_threshold_slider_updates_the_exact_sample_and_invalidates_preview(self):
        page = self.page
        self.open_workbench()
        page.locator("#wf-example").click()
        page.locator('#wf-form [name="kind"]').select_option("outgoing")
        expect(page.locator("#wf-rule-summary")).to_contain_text("sends the selected ERC-20")
        self.preview()
        slider = page.locator("#wf-threshold-slider")
        sample = page.locator('#wf-form [name="sample"]')
        outcome = page.locator("#wf-threshold-outcome")
        slider.press("Home")
        expect(sample).to_have_value("98")
        expect(outcome).to_have_text("Below minimum")
        expect(page.locator("#wf-export")).to_be_disabled()
        slider.press("ArrowRight")
        slider.press("ArrowRight")
        expect(sample).to_have_value("100")
        expect(outcome).to_have_text("Would trigger")

        maximum = 2**256 - 1
        page.locator('[data-node="condition"]').click()
        page.locator('#wf-form [name="minimum"]').fill(str(maximum))
        slider.press("End")
        expect(sample).to_have_value(str(maximum))
        expect(slider).to_have_attribute("aria-valuetext", f"{maximum} raw units")
        expect(outcome).to_have_text("Would trigger")
        slider.press("ArrowLeft")
        expect(sample).to_have_value(str(maximum - 1))
        expect(outcome).to_have_text("Below minimum")
        self.assert_no_errors()

    def test_canvas_simulation_states_and_invalidation(self):
        page=self.page
        self.open_workbench()
        canvas=page.locator("#wf-canvas")
        expect(canvas).to_have_attribute("data-preview-state","idle")
        page.locator("#wf-example").click()
        self.preview()
        expect(canvas).to_have_attribute("data-preview-state","matched")
        expect(canvas.locator('[data-node=trigger]')).to_have_attribute("data-result","assumed")
        expect(canvas.locator('[data-node=action]')).to_have_attribute("data-result","expected")
        canvas.locator('[data-node=condition]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        expect(canvas).to_have_attribute("data-preview-state","idle")
        expect(canvas.locator('[data-node=action]')).to_have_attribute("data-result","idle")
        self.preview(False)
        expect(canvas).to_have_attribute("data-preview-state","blocked")
        expect(canvas.locator('[data-node=condition]')).to_have_attribute("data-result","blocked")
        expect(canvas.locator('[data-node=action]')).to_contain_text("No callback expected")
        expect(canvas.locator('[data-edge=callback]')).to_have_attribute("data-result","skipped")
        page.locator("#wf-new").click()
        expect(canvas).to_have_attribute("data-preview-state","idle")
        self.assert_no_errors()

    def test_evidence_graph_and_copy_identifiers(self):
        page=self.page
        self.context.grant_permissions(["clipboard-read","clipboard-write"])
        page.goto(self.live_server_url+"/studio/#verify")
        flow=page.locator("#proof-flow")
        expect(flow.locator("[data-proof-stage]")).to_have_count(3)
        self.assertEqual(flow.locator("[data-proof-stage]").evaluate_all("(nodes) => nodes.map(n => n.dataset.proofStage)"),["origin","reaction","destination"])
        expect(page.locator(".evidence-correlation-bar")).to_contain_text("One shared event identity")
        stage=flow.locator('[data-proof-stage="origin"]')
        stage.locator("summary").click()
        transaction=stage.locator("code").nth(1).inner_text()
        stage.get_by_role("button",name="Copy transaction hash").click()
        expect(page.locator("#proof-copy-status")).to_have_text("Copied transaction hash to clipboard.")
        self.assertEqual(page.evaluate("navigator.clipboard.readText()"),transaction)
        page.locator(".correlation-details summary").click()
        event=page.locator(".trace-id").inner_text()
        page.get_by_role("button",name="Copy event ID").click()
        expect(page.locator("#proof-copy-status")).to_have_text("Copied event ID to clipboard.")
        self.assertEqual(page.evaluate("navigator.clipboard.readText()"),event)
        self.assert_no_errors()

    def test_landing_hero_layout_desktop_and_mobile(self):
        page=self.page
        page.set_viewport_size({"width":1440,"height":900})
        page.goto(self.live_server_url+"/")
        intro=page.locator(".landing-intro").bounding_box()
        demo=page.locator("#try").bounding_box()
        self.assertGreater(demo["x"],intro["x"]+intro["width"]-1)
        self.assertLess(demo["y"],450)
        expect(page.locator("#demo-verdict")).to_be_visible()
        expect(page.locator(".landing-node-icon")).to_have_count(3)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),1442)
        page.set_viewport_size({"width":390,"height":844})
        intro=page.locator(".landing-intro").bounding_box()
        demo=page.locator("#try").bounding_box()
        self.assertGreaterEqual(demo["y"],intro["y"]+intro["height"]-1)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        page.locator("#demo-threshold").focus()
        page.locator("#demo-threshold").press("End")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would not trigger.")
        self.assert_no_errors()

    def test_guided_editor_order_and_readable_review(self):
        page=self.page
        self.open_workbench()
        page.locator("#wf-example").click()
        page.locator("#wf-step-next").click()
        expect(page.locator('[data-guide-step=condition]')).to_have_attribute("aria-current","step")
        page.locator("#wf-step-next").click()
        expect(page.locator('[data-guide-step=action]')).to_have_attribute("aria-current","step")
        page.locator("#wf-step-next").click()
        expect(page.locator('#wf-form button[type=submit]')).to_be_focused()
        self.assertGreater(page.locator(".workflow-runbar").bounding_box()["y"],page.locator("#wf-canvas").bounding_box()["y"])
        self.preview()
        expect(page.locator("#wf-review-fields")).to_be_visible()
        expect(page.locator("#wf-review-fields")).to_contain_text("Not deployed")
        expect(page.locator("#wf-review-fields")).to_contain_text("Record alert")
        expect(page.locator("#wf-status")).to_be_focused()
        page.locator('[data-node=condition]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        expect(page.locator("#wf-review-fields")).to_be_hidden()
        self.preview(False)
        expect(page.locator("#wf-review-fields")).to_contain_text("None")
        self.assert_no_errors()

    def test_preflight_and_contextual_next_action(self):
        page=self.page
        self.open_workbench()
        expect(page.locator("#wf-check-hint")).to_contain_text("wallet")
        page.locator("#wf-example").click()
        expect(page.locator("#wf-check-trigger")).to_have_text("Incoming ERC-20")
        expect(page.locator("#wf-check-token-row")).to_be_visible()
        expect(page.locator("#wf-check-condition")).to_have_text("≥ 100 raw units")
        expect(page.locator("#wf-check-sample")).to_have_text("150 raw units")
        expect(page.locator("#wf-check-hint")).to_contain_text("ready for server validation")
        self.preview()
        expect(page.locator("#wf-next-title")).to_have_text("Your rule would trigger")
        page.locator("#wf-adjust-condition").click()
        expect(page.locator('#wf-form [name=minimum]')).to_be_focused()
        page.locator('#wf-form [name=minimum]').fill("151")
        expect(page.locator("#wf-next-result")).to_be_hidden()
        expect(page.locator("#wf-check-condition")).to_have_text("≥ 151 raw units")
        self.preview(False)
        expect(page.locator("#wf-next-title")).to_have_text("Your rule would not trigger")
        self.assert_no_errors()

    def test_compact_workspace_geometry_and_draft_toolbar(self):
        page=self.page
        page.set_viewport_size({"width":1366,"height":768})
        self.open_workbench()
        expect(page.locator("#wf-drafts")).to_have_attribute("data-state","ready")
        # Measure in one browser task after asynchronous draft hydration.
        boxes=page.evaluate("""() => Object.fromEntries([".designer-main",".designer-sidebar","#wf-canvas",".designer-inspector"].map(selector=>[selector,document.querySelector(selector).getBoundingClientRect().toJSON()]))""")
        main=boxes[".designer-main"]
        drafts=boxes[".designer-sidebar"]
        canvas=boxes["#wf-canvas"]
        inspector=boxes[".designer-inspector"]
        self.assertLessEqual(drafts["height"],140)
        self.assertLessEqual(drafts["y"]+drafts["height"],main["y"]+2)
        self.assertGreater(inspector["x"],canvas["x"])
        self.assertLess(canvas["y"],500)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),1368)
        page.locator("#wf-example").click()
        self.preview()
        page.locator("#wf-save").click()
        expect(page.locator("#wf-drafts .library-item")).to_have_count(1)
        expect(page.locator("#wf-drafts")).to_have_attribute("data-state","ready")
        expect(page.locator("#wf-draft-empty")).to_be_hidden()
        page.set_viewport_size({"width":390,"height":844})
        canvas=page.locator("#wf-canvas").bounding_box()
        inspector=page.locator(".designer-inspector").bounding_box()
        self.assertGreaterEqual(inspector["y"],canvas["y"]+canvas["height"]-2)
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"),392)
        self.assert_no_errors()

    def test_guided_local_deployment_handoff(self):
        page=self.page
        self.open_workbench()
        page.locator("#wf-example").click()
        self.preview()
        page.locator("#wf-prepare").click()
        expect(page.locator("#deployment-title")).to_be_focused()
        expect(page.locator('[data-deploy-step=plan]')).to_have_attribute("aria-current","step")
        expect(page.locator("#handoff-example-warning")).to_be_visible()
        page.locator("#handoff-next").click()
        expect(page.locator('[data-deploy-step=export]')).to_have_attribute("aria-current","step")
        with page.expect_download() as download:
            page.locator("#handoff-export").click()
        plan=json.loads(Path(download.value.path()).read_bytes())
        self.assertEqual(plan["deployment"]["status"],"not_deployed")
        expect(page.locator("#handoff-download-status")).to_contain_text("Download requested")
        page.locator("#handoff-funding").click()
        expect(page.locator('[data-deploy-step=fund]')).to_have_attribute("aria-current","step")
        expect(page.locator("#handoff-stage-fund")).to_contain_text("not confirmed readiness")
        page.locator("#handoff-fund-back").click()
        expect(page.locator('[data-deploy-step=export]')).to_have_attribute("aria-current","step")
        page.locator('.wb-tabs [data-wb-link="build"]').click()
        page.locator('[data-node=condition]').click()
        page.locator('#wf-form [name=minimum]').fill("151")
        page.locator('.wb-tabs [data-wb-link="manage"]').click()
        expect(page.locator("#handoff-details")).to_be_hidden()
        expect(page.locator("#handoff-export")).to_be_disabled()
        expect(page.locator('[data-deploy-step=plan]')).to_have_attribute("aria-current","step")
        self.assert_no_errors()

    def test_integrated_visual_acceptance_desktop(self):
        from tools import hosted_guest_acceptance as acceptance
        from unittest.mock import patch
        with patch.object(acceptance,"BASE",self.live_server_url), patch.object(acceptance,"OUTPUT",Path("ci-visual-screenshots")):
            acceptance.OUTPUT.mkdir(exist_ok=True)
            acceptance.check(self.browser,"desktop",1366,768)

    def test_integrated_visual_acceptance_mobile(self):
        from tools import hosted_guest_acceptance as acceptance
        from unittest.mock import patch
        with patch.object(acceptance,"BASE",self.live_server_url), patch.object(acceptance,"OUTPUT",Path("ci-visual-screenshots")):
            acceptance.OUTPUT.mkdir(exist_ok=True)
            acceptance.check(self.browser,"mobile",390,844)

    def test_section_navigation_resets_scroll_and_preserves_inputs(self):
        page=self.page
        self.open_workbench()
        page.locator("#wf-example").click()
        self.preview()
        page.locator("#wf-output").scroll_into_view_if_needed()
        page.locator("#wf-next-result a[data-wb-link=evidence]").click()
        expect(page.locator("#verify")).to_be_focused()
        self.assertLessEqual(page.evaluate("window.scrollY"),page.locator("#workbench").evaluate("(e)=>e.offsetTop")+2)
        page.locator('.wb-tabs [data-wb-link="build"]').click()
        expect(page.locator("#build")).to_be_focused()
        expect(page.locator('#wf-form [name=minimum]')).to_have_value("100")
        expect(page.locator("#wf-status")).to_have_text("Condition matched")
        self.assert_no_errors()

    def test_wallet_readiness_explicit_connection_and_balance(self):
        self.context.add_init_script("""(() => {
          const listeners={}, calls=[];let chain='0x14a34',account='0x'+'ab'.repeat(20);
          window.walletCalls=calls;
          window.ethereum={on:(name,fn)=>listeners[name]=fn,removeListener:(name)=>delete listeners[name],
            request:async({method,params})=>{calls.push(method);
              if(method==='eth_requestAccounts'||method==='eth_accounts')return [account];
              if(method==='eth_chainId')return chain;
              if(method==='wallet_switchEthereumChain'){chain=params[0].chainId;listeners.chainChanged?.(chain);return null;}
              if(method==='eth_getBalance')return '0xde0b6b3a7640000';
              throw Error('unexpected '+method);
            }};
          window.changeWallet=()=>{account='0x'+'cd'.repeat(20);listeners.accountsChanged?.([account]);};
        })()""")
        self.open_workbench()
        page=self.page
        page.locator('.wb-tabs [data-wb-link="manage"]').click()
        self.assertEqual(page.evaluate("typeof window.ethereum.request"),"function")
        self.assertEqual(page.evaluate("window.walletCalls"),[])
        page.locator("#wallet-connect").click()
        expect(page.locator("#wallet-account")).to_have_text("0x"+"ab"*20)
        for chain,currency in ((84532,"ETH"),(5318007,"REACT"),(1301,"ETH")):
            card=page.locator(f'[data-wallet-network="{chain}"]')
            card.locator("[data-wallet-check]").click()
            expect(card.locator("[data-wallet-balance]")).to_have_text("1 "+currency)
        expect(page.locator("#wallet-status")).to_contain_text("not confirmed")
        page.evaluate("changeWallet()")
        expect(page.locator("#wallet-account")).to_have_text("Not connected")
        expect(page.locator("[data-wallet-balance]")).to_have_text(["Not checked"]*3)
        self.assertTrue(set(page.evaluate("walletCalls")) <= {"eth_requestAccounts","eth_accounts","eth_chainId","wallet_switchEthereumChain","eth_getBalance"})
        self.assert_no_errors()

    def test_wallet_readiness_rejected_connection(self):
        self.context.add_init_script("""(() => {window.ethereum={request:async()=>{throw {code:4001}}};})()""")
        self.open_workbench()
        page=self.page
        page.locator('.wb-tabs [data-wb-link="manage"]').click()
        self.assertEqual(page.evaluate("typeof window.ethereum.request"),"function")
        page.locator("#wallet-connect").click()
        expect(page.locator("#wallet-status")).to_contain_text("rejected")
        expect(page.locator("#wallet-account")).to_have_text("Not connected")
        expect(page.locator('[data-wallet-network="84532"] [data-wallet-check]')).to_be_disabled()
        self.assert_no_errors()
