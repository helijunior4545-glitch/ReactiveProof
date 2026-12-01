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
