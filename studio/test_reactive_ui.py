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
