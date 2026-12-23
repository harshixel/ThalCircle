from datetime import datetime, time, timedelta

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import engine
from .models import GROUPS, Camp, Invitation, Notification, Patient, Profile, Stock, Transfusion

BLOOD_GROUPS = [g for g, _ in GROUPS]


def need(request, *roles):
    profile = getattr(request.user, "profile", None)
    if not profile or profile.role not in roles:
        raise PermissionDenied("Your account cannot do this.")
    return profile


def text(data, key, limit=80):
    value = str(data.get(key, "")).strip()
    if not value or len(value) > limit:
        raise ValidationError({"detail": f"Enter a valid {key.replace('_', ' ')}."})
    return value


def number(data, key, low, high):
    try:
        value = int(data.get(key))
    except (TypeError, ValueError):
        value = None
    if value is None or not low <= value <= high:
        raise ValidationError({"detail": f"{key} must be between {low} and {high}."})
    return value


def choice(data, key, options):
    if data.get(key) not in options:
        raise ValidationError({"detail": f"Choose a valid {key.replace('_', ' ')}."})
    return data[key]


def day(data, key):
    try:
        value = parse_date(str(data.get(key, "")))
    except ValueError:
        value = None
    if not value:
        raise ValidationError({"detail": f"Choose a valid {key.replace('_', ' ')}."})
    return value


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(username=request.data.get("username"), password=request.data.get("password"))
    if not user or not hasattr(user, "profile"):
        raise ValidationError({"detail": "Wrong username or password."})
    return Response({"token": Token.objects.get_or_create(user=user)[0].key})


@api_view(["POST"])
@permission_classes([AllowAny])
@transaction.atomic
def register(request):
    d = request.data
    role = choice(d, "role", ["donor", "family"])
    username, password = text(d, "username", 30), str(d.get("password", ""))
    if len(password) < 8:
        raise ValidationError({"detail": "Password needs at least 8 characters."})
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError({"detail": "That username is taken."})
    if not d.get("consent"):
        raise ValidationError({"detail": "Please give consent to store your details."})
    fields = {"role": role, "name": text(d, "name"), "phone": text(d, "phone", 15)}
    if role == "donor":
        fields["blood_group"] = choice(d, "blood_group", BLOOD_GROUPS)
        fields["sex"] = choice(d, "sex", ["M", "F"])
        fields["last_donation"] = day(d, "last_donation") if d.get("last_donation") else None
    user = User.objects.create_user(username, password=password)
    Profile.objects.create(user=user, **fields)
    return Response({"token": Token.objects.create(user=user).key})


def invite_json(inv, viewer):
    data = {"id": inv.id, "status": inv.status, "needs_reconfirm": bool(inv.check_by),
            "stage": inv.check_stage}
    if viewer.role != "donor":
        data.update(donor=inv.donor.name, phone=inv.donor.masked_phone())
    return data


def transfusion_json(t, viewer):
    rows = engine.bank_stock(t.patient.blood_group, engine.now())
    banks = [{k: r[k] for k in ("bank", "units", "stale")} for r in rows]
    return {"banks": banks, "stock_ok": sum(b["units"] for b in banks if not b["stale"]) >= t.units,
            "id": t.id, "patient": t.patient.name, "blood_group": t.patient.blood_group,
            "due": t.due, "units": t.units, "status": t.status, "coverage": engine.coverage(t),
            "invites": [invite_json(i, viewer) for i in t.invites.all()]}


@api_view(["GET"])
def dashboard(request):
    me = need(request, "coordinator", "family", "donor", "bank")
    engine.tick()
    when = engine.now()
    data = {
        "me": {"name": me.name, "role": me.role, "blood_group": me.blood_group,
               "available": me.available, "telegram_code": me.telegram_code if me.role != "bank" else "",
               "telegram_linked": bool(me.telegram_chat_id)},
        "now": when,
        "inbox": list(Notification.objects.filter(user=request.user)
                      .order_by("-created", "-id").values("id", "text", "created")[:30]),
        "stock": [{"bank": s.bank.name, "bank_id": s.bank_id, "blood_group": s.blood_group,
                   "units": s.units, "updated_at": s.updated_at,
                   "stale": when - s.updated_at > timedelta(hours=24)}
                  for s in Stock.objects.select_related("bank").order_by("bank__name", "blood_group")],
        "camps": list(Camp.objects.filter(date__gte=timezone.localtime(when).date())
                      .order_by("date").values("id", "title", "place", "date")),
        "places": [{"type": "bank", "label": b.name, "lat": b.lat, "lng": b.lng}
                   for b in Profile.objects.filter(role="bank", lat__isnull=False)],
    }
    qs = Transfusion.objects.select_related("patient").prefetch_related("invites__donor").order_by("due")
    if me.role in ("coordinator", "family"):
        if me.role == "family":
            qs = qs.filter(patient__family=request.user)
            patients = Patient.objects.filter(family=request.user)
        else:
            patients = Patient.objects.all()
            # approximate donor positions only (about 1 km), coordinator view only
            data["places"] += [{"type": "donor", "label": f"{d.blood_group} donor",
                                "lat": round(d.lat, 2), "lng": round(d.lng, 2)}
                               for d in Profile.objects.filter(role="donor", lat__isnull=False, available=True)]
        data["patients"] = list(patients.values("id", "name", "blood_group"))
        data["transfusions"] = [transfusion_json(t, me) for t in qs]
    elif me.role == "donor":
        data["invites"] = [
            {**invite_json(i, me), "due": i.transfusion.due, "reply_by": i.reply_by,
             "open": i.status in Invitation.ACTIVE and i.transfusion.status == "planned"
             and i.transfusion.due > when}
            for i in me.invites.select_related("transfusion").order_by("-transfusion__due")]
    return Response(data)


@api_view(["POST"])
def add_patient(request):
    me = need(request, "coordinator", "family")
    Patient.objects.create(name=text(request.data, "name"), family=me.user,
                           blood_group=choice(request.data, "blood_group", BLOOD_GROUPS))
    return Response({"ok": True})


@api_view(["POST"])
@transaction.atomic
def add_transfusion(request):
    me = need(request, "coordinator", "family")
    patients = Patient.objects.all() if me.role == "coordinator" else Patient.objects.filter(family=me.user)
    patient = patients.filter(id=number(request.data, "patient", 1, 10**9)).first()
    if not patient:
        raise ValidationError({"detail": "Patient not found."})
    due = timezone.make_aware(datetime.combine(day(request.data, "date"), time(10, 0)))
    if due <= engine.now():
        raise ValidationError({"detail": "Choose a future date (compare with the app's clock)."})
    t = Transfusion.objects.create(patient=patient, due=due, units=number(request.data, "units", 1, 6))
    engine.fill(t, engine.now())
    return Response({"ok": True})


def own_transfusion(request, pk):
    me = need(request, "coordinator", "family")
    qs = Transfusion.objects.filter(id=pk, status="planned")
    if me.role == "family":
        qs = qs.filter(patient__family=me.user)
    t = qs.first()
    if not t:
        raise ValidationError({"detail": "Transfusion not found or already closed."})
    return t


@api_view(["POST"])
@transaction.atomic
def close_transfusion(request, pk):
    """action=cancel, or action=done with the invite ids of donors who actually donated."""
    t = own_transfusion(request, pk)
    action = choice(request.data, "action", ["done", "cancel"])
    donated = request.data.get("donated") or []
    if action == "done" and t.due > engine.now() + timedelta(hours=12):
        raise ValidationError({"detail": "You can complete it only near or after the due time."})
    for inv in t.invites.filter(status__in=Invitation.ACTIVE).select_related("donor__user"):
        if action == "done" and inv.id in donated and inv.status == "confirmed":
            inv.status = "donated"
            inv.donor.last_donation = timezone.localtime(t.due).date()
            inv.donor.save(update_fields=["last_donation"])
            engine.notify(inv.donor.user, "Thank you for donating. You helped a child today.")
        else:
            inv.status = "released"
            engine.notify(inv.donor.user, f"You are no longer booked for {engine.fmt(t)}.")
        inv.check_by = None
        inv.save()
    t.status = "done" if action == "done" else "cancelled"
    t.save()
    return Response({"ok": True})


@api_view(["POST"])
def respond(request, pk):
    me = need(request, "donor")
    inv = me.invites.filter(id=pk).select_related("transfusion__patient", "donor").first()
    if not inv or not engine.reply(inv, choice(request.data, "answer", ["yes", "no"]) == "yes"):
        raise ValidationError({"detail": "This request is closed."})
    return Response({"ok": True})


@api_view(["POST"])
def availability(request):
    me = need(request, "donor")
    me.available = bool(request.data.get("available"))
    me.save(update_fields=["available"])
    return Response({"ok": True})


@api_view(["POST"])
@transaction.atomic
def update_stock(request):
    me = need(request, "bank")
    group = choice(request.data, "blood_group", BLOOD_GROUPS)
    units = number(request.data, "units", 0, 999)
    old = Stock.objects.filter(bank=me, blood_group=group).first()
    Stock.objects.update_or_create(bank=me, blood_group=group,
                                   defaults={"units": units, "updated_at": engine.now()})
    # alert once, when stock first falls below the limit
    if units < engine.LOW_STOCK and (old is None or old.units >= engine.LOW_STOCK):
        engine.alert_donors(f"Shortage: {me.name} is low on {group}. Please donate if you can.", group)
    return Response({"ok": True})


@api_view(["POST"])
@transaction.atomic
def add_camp(request):
    me = need(request, "bank")
    camp = Camp.objects.create(bank=me, title=text(request.data, "title", 100),
                               place=text(request.data, "place", 100), date=day(request.data, "date"))
    sent = engine.alert_donors(f"Donation camp: {camp.title}, {camp.place} on {camp.date:%d %b}.")
    return Response({"sent": sent})


@api_view(["POST"])
def simulate(request):
    need(request, "coordinator")
    engine.advance(number(request.data, "hours", 1, 168))
    return Response({"ok": True})
