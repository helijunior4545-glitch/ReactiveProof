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
