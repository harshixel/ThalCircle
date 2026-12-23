import secrets

from django.contrib.auth.models import User
from django.db import models

GROUPS = [(g, g) for g in ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]]


def link_code():
    return secrets.token_hex(4)


class Profile(models.Model):
    ROLES = [(r, r) for r in ["coordinator", "family", "donor", "bank"]]
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=12, choices=ROLES)
    name = models.CharField(max_length=80)
    phone = models.CharField(max_length=15, blank=True)
    blood_group = models.CharField(max_length=3, choices=GROUPS, blank=True)
    sex = models.CharField(max_length=1, choices=[("M", "Male"), ("F", "Female")], blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    last_donation = models.DateField(null=True, blank=True)
    available = models.BooleanField(default=True)  # consent to receive invitations
    last_invited = models.DateTimeField(null=True, blank=True)
    missed = models.PositiveIntegerField(default=0)  # private reliability history
    telegram_chat_id = models.CharField(max_length=30, blank=True)
    telegram_code = models.CharField(max_length=8, default=link_code)

    def masked_phone(self):
        return "******" + self.phone[-4:] if self.phone else ""


class Patient(models.Model):
    name = models.CharField(max_length=80)
    blood_group = models.CharField(max_length=3, choices=GROUPS)
    family = models.ForeignKey(User, on_delete=models.CASCADE, related_name="patients")


class Transfusion(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    due = models.DateTimeField()
    units = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=10, default="planned")  # planned / done / cancelled
    shortage_flagged = models.BooleanField(default=False)
    stock_checked = models.BooleanField(default=False)


class Invitation(models.Model):
    ACTIVE = ["invited", "confirmed"]
    transfusion = models.ForeignKey(Transfusion, on_delete=models.CASCADE, related_name="invites")
    donor = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="invites")
    status = models.CharField(max_length=10, default="invited")
    invited_at = models.DateTimeField()
    reply_by = models.DateTimeField()
    check_stage = models.PositiveSmallIntegerField(default=0)  # last reconfirm stage asked: 72 or 24
    check_by = models.DateTimeField(null=True, blank=True)  # set while waiting for reconfirmation


class Stock(models.Model):
    bank = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="stock")
    blood_group = models.CharField(max_length=3, choices=GROUPS)
    units = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField()

    class Meta:
        unique_together = ("bank", "blood_group")


class Camp(models.Model):
    bank = models.ForeignKey(Profile, on_delete=models.CASCADE)
    title = models.CharField(max_length=100)
    place = models.CharField(max_length=100)
    date = models.DateField()


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.CharField(max_length=300)
    created = models.DateTimeField()


class SimClock(models.Model):
    offset_hours = models.PositiveIntegerField(default=0)
