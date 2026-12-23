from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Camp, Patient, Profile, Stock

PASSWORD = "demo12345"


def make(username, role, name, **extra):
    user = User.objects.create_user(username, password=PASSWORD)
    return Profile.objects.create(user=user, role=role, name=name, **extra)


class Command(BaseCommand):
    help = "Erase the database and load fictional demo data."

    def handle(self, *args, **options):
        call_command("flush", interactive=False, verbosity=0)
        make("coordinator", "coordinator", "Demo Coordinator")
        family = make("family", "family", "Demo Family", phone="9000000000")
        Patient.objects.create(name="Demo Child", blood_group="B+", family=family.user)
        for i in range(1, 7):
            make(f"donor{i}", "donor", f"Demo Donor {i}", blood_group="B+", sex="M" if i % 2 else "F",
                 phone=f"90000000{i:02d}", lat=16.85 + i * 0.006, lng=74.58 + (i % 3) * 0.009)
        banks = [("bank1", "Demo Blood Bank A", 16.854, 74.564), ("bank2", "Demo Blood Bank B", 16.842, 74.601)]
        for n, (username, name, lat, lng) in enumerate(banks):
            bank = make(username, "bank", name, lat=lat, lng=lng)
            for j, group in enumerate(["A+", "B+", "O+", "AB+"]):
                Stock.objects.create(bank=bank, blood_group=group, units=4 + j + n,
                                     updated_at=timezone.now() - timedelta(hours=2 + n * 30))
        for username, title, place, days in [("bank1", "Demo Winter Camp", "College Campus", 7),
                                             ("bank2", "Demo Community Camp", "Town Hall", 15)]:
            Camp.objects.create(bank=Profile.objects.get(user__username=username), title=title, place=place,
                                date=timezone.localdate() + timedelta(days=days))
        self.stdout.write(f"Demo data ready. Password for every account: {PASSWORD}")
