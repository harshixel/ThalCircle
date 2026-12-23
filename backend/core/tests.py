from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient


class FlowTests(TestCase):
    def setUp(self):
        call_command("seed", verbosity=0, stdout=StringIO())

    def client_for(self, username):
        c = APIClient()
        token = c.post("/api/login/", {"username": username, "password": "demo12345"}).data["token"]
        c.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        return c

    def book(self, days=10, units=2):
        family = self.client_for("family")
        patient = family.get("/api/dashboard/").data["patients"][0]["id"]
        date = (timezone.localtime() + timedelta(days=days)).date().isoformat()
        r = family.post("/api/transfusions/", {"patient": patient, "date": date, "units": units})
        self.assertEqual(r.status_code, 200, r.data)
        return family

    def t(self, client):
        return client.get("/api/dashboard/").data["transfusions"][0]

    def test_confirm_drop_and_backup(self):
        family = self.book()
        self.assertEqual(self.t(family)["coverage"], "amber")
        for name in ["donor1", "donor2"]:
            donor = self.client_for(name)
            inv = donor.get("/api/dashboard/").data["invites"][0]
            donor.post(f"/api/invites/{inv['id']}/respond/", {"answer": "yes"})
        self.assertEqual(self.t(family)["coverage"], "green")
        donor = self.client_for("donor1")
        inv = donor.get("/api/dashboard/").data["invites"][0]
        donor.post(f"/api/invites/{inv['id']}/respond/", {"answer": "no"})
        t = self.t(family)
        self.assertEqual(t["coverage"], "amber")
        self.assertEqual([i["donor"] for i in t["invites"] if i["status"] == "invited"], ["Demo Donor 3"])
        self.assertTrue(t["invites"][0]["phone"].startswith("******"))

    def test_no_reply_calls_backup_then_red(self):
        family = self.book()
        boss = self.client_for("coordinator")
        boss.post("/api/simulate/", {"hours": 25})
        statuses = [i["status"] for i in self.t(family)["invites"]]
        self.assertEqual(statuses.count("no_reply"), 2)
        self.assertEqual(statuses.count("invited"), 2)
        boss.post("/api/simulate/", {"hours": 72})
        self.assertEqual(self.t(family)["coverage"], "red")

    def test_reconfirm_and_complete(self):
        family = self.book(days=5, units=1)
        donor = self.client_for("donor1")
        inv = donor.get("/api/dashboard/").data["invites"][0]
        url = f"/api/invites/{inv['id']}/respond/"
        donor.post(url, {"answer": "yes"})
        boss = self.client_for("coordinator")
        for _ in range(200):
            if donor.get("/api/dashboard/").data["invites"][0]["needs_reconfirm"]:
                break
            boss.post("/api/simulate/", {"hours": 1})
        self.assertEqual(donor.post(url, {"answer": "yes"}).status_code, 200)
        self.assertEqual(self.t(family)["coverage"], "green")

    def test_permissions_and_validation(self):
        donor = self.client_for("donor1")
        self.assertEqual(donor.post("/api/simulate/", {"hours": 1}).status_code, 403)
        self.assertEqual(donor.post("/api/stock/", {"blood_group": "B+", "units": 1}).status_code, 403)
        bank = self.client_for("bank1")
        self.assertEqual(bank.post("/api/stock/", {"blood_group": "B+", "units": 1}).status_code, 200)
        self.assertIn("Shortage", donor.get("/api/dashboard/").data["inbox"][0]["text"])
        self.assertEqual(bank.post("/api/camps/", {"title": "x", "place": "y", "date": "2027-02-31"}).status_code, 400)

    def test_recent_donor_not_invited(self):
        from core.models import Profile
        Profile.objects.filter(user__username="donor1").update(last_donation=timezone.localdate())
        family = self.book()
        self.assertNotIn("Demo Donor 1", [i["donor"] for i in self.t(family)["invites"]])

    def test_bank_stock_check(self):
        family = self.book(days=2, units=2)
        self.assertTrue(self.t(family)["stock_ok"])
        self.client_for("bank1").post("/api/stock/", {"blood_group": "B+", "units": 1})
        self.assertFalse(self.t(family)["stock_ok"])
        bank2 = self.client_for("bank2")
        self.assertIn("Please update", bank2.get("/api/dashboard/").data["inbox"][0]["text"])
