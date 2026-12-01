from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

class AccountRulesTests(TestCase):
    def setUp(self):
        self.a=get_user_model().objects.create_user(username="rule-a")
        self.b=get_user_model().objects.create_user(username="rule-b")
        self.url=reverse("reactive_account_rules")
    def test_authentication(self):
        self.assertEqual(self.client.get(self.url).status_code,401)
    def test_crud_and_isolation(self):
        self.client.force_login(self.a)
        r=self.client.post(self.url,{"name":"First","threshold":100})
        self.assertEqual(r.status_code,201)
        detail=reverse("reactive_account_rule",args=[r.json()["id"]])
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(self.url).json()["rules"],[])
        self.assertEqual(self.client.get(detail).status_code,404)
        self.assertEqual(self.client.post(detail,{"name":"Other","threshold":2}).status_code,404)
        self.assertEqual(self.client.delete(detail).status_code,404)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(detail,{"name":"Updated","threshold":200}).json()["threshold"],200)
        self.assertEqual(self.client.post(detail,{"name":"Invalid","threshold":-1}).status_code,400)
        self.assertEqual(self.client.delete(detail).status_code,200)
        self.assertEqual(self.client.get(detail).status_code,404)
