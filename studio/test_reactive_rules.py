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
