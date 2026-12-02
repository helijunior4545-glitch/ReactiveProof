"""Read-only hosted guest smoke test, apart from two non-persistent preview POSTs."""
import hashlib
import json
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("REACTIVE_ACCEPTANCE_BASE", "https://p-0c87d8c871ce4927a8527f3a52bac0a8.lojasnova.com.br").rstrip("/")
RELEASE = "10.0.0"
OUTPUT = Path(os.environ.get("REACTIVE_ACCEPTANCE_OUTPUT", "hosted-screenshots"))

def check(browser, name, width, height):
    context = browser.new_context(viewport={"width": width, "height": height}, accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    posts = []
    page.on("request", lambda request: posts.append(request.url) if request.method == "POST" else None)
    try:
        response = page.goto(BASE + "/", wait_until="domcontentloaded", timeout=30000)
        assert response and response.ok, "Landing HTTP failure"
        expect(page.locator('meta[name="reactiveproof-release"]')).to_have_attribute("content", RELEASE)
        expect(page.locator("#demo-verdict")).to_have_text("Automation would trigger.")
        page.screenshot(path=str(OUTPUT / (name + "-landing.png")), full_page=True)
        page.locator("#demo-threshold").focus()
        page.locator("#demo-threshold").press("End")
        expect(page.locator("#demo-verdict")).to_have_text("Automation would not trigger.")
        page.locator("#demo-continue").click()
        expect(page.locator('meta[name="reactiveproof-release"]')).to_have_attribute("content", RELEASE)
        expect(page.locator("#wf-status")).to_have_text("Condition not matched")
        expect(page.locator("#wf-form [name=minimum]")).to_have_value("300")
        expect(page.locator("#wf-export")).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth") <= width + 2
        page.screenshot(path=str(OUTPUT / (name + "-workbench.png")), full_page=True)
        expect(page.locator("#wf-next-title")).to_have_text("Your rule would not trigger")
        page.locator("#wf-adjust-condition").click()
        expect(page.locator('#wf-form [name=minimum]')).to_be_focused()
        page.locator('#wf-form [name=minimum]').fill("100")
        expect(page.locator("#wf-export")).to_be_disabled()
        expect(page.locator("#wf-check-condition")).to_have_text("≥ 100 raw units")
        page.locator("#wf-before-preview").scroll_into_view_if_needed()
        page.screenshot(path=str(OUTPUT / (name + "-configuration.png")), full_page=True)
        page.locator("#wf-form button[type=submit]").click()
        expect(page.locator("#wf-status")).to_have_text("Condition matched")
        expect(page.locator("#wf-review-fields")).to_contain_text("Record alert")
        expect(page.locator("#wf-export")).to_be_enabled()
        page.screenshot(path=str(OUTPUT / (name + "-matched.png")), full_page=True)
        page.locator("#wf-prepare").click()
        expect(page.locator("#handoff-details")).to_be_hidden()
        page.locator("#local-cli-deployment summary").click()
        expect(page.locator("#handoff-details")).to_be_visible()
        expect(page.locator("#handoff-example-warning")).to_be_visible()
        expect(page.locator("#handoff-minimum")).to_have_text("100")
        page.locator("#handoff-next").click()
        expect(page.locator('[data-deploy-step=export]')).to_have_attribute("aria-current", "step")
        with page.expect_download() as workflow:
            page.locator("#handoff-export").click()
        plan = json.loads(Path(workflow.value.path()).read_bytes())
        assert plan["deployment"]["status"] == "not_deployed"
        assert plan["preview"]["transactions"] == [] and plan["live"] is False
        assert plan["minimum"] == "100" and plan["sample"] == "150"
        page.locator("#handoff-funding").click()
        expect(page.locator('[data-deploy-step=fund]')).to_have_attribute("aria-current", "step")
        assert page.evaluate("document.documentElement.scrollWidth") <= width + 2
        page.screenshot(path=str(OUTPUT / (name + "-handoff.png")), full_page=True)
        page.locator('.wb-tabs [data-wb-link="evidence"]').click()
        expect(page.locator(".execution-count")).to_contain_text("3/3")
        expect(page.locator(".public-execution .trace-stage")).to_have_count(3)
        expect(page.locator("#trace-discovery")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth") <= width + 2
        page.screenshot(path=str(OUTPUT / (name + "-evidence.png")), full_page=True)
        with page.expect_download() as receipt:
            page.get_by_role("link", name="Download receipt archive").click()
        archive = Path(receipt.value.path()).read_bytes()
        assert len(json.loads(archive)["execution"]["receipts"]) == 3
        with page.expect_download() as report:
            page.get_by_role("link", name="Download execution report").click()
        assert hashlib.sha256(archive).hexdigest() in Path(report.value.path()).read_text()
        assert posts == [BASE + "/studio/api/workflows/"] * 2, posts
        assert page.locator("#wf-drafts .library-item").count() == 0
        assert not errors, errors
        print(name + ": hosted guest acceptance passed")
    except Exception:
        try:
            page.screenshot(path=str(OUTPUT / (name + "-failure.png")), full_page=True, timeout=5000)
        except Exception:
            pass
        raise
    finally:
        context.close()

def main():
    OUTPUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            failures = []
            for name, width, height in (("desktop", 1366, 768), ("mobile", 390, 844)):
                try:
                    check(browser, name, width, height)
                except Exception as error:
                    failures.append(name)
                    print(f"{name}: {error}", file=sys.stderr)
            if failures:
                raise SystemExit("Acceptance failed: " + ", ".join(failures))
        finally:
            browser.close()

if __name__ == "__main__":
    main()
