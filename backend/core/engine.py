"""All booking rules live here: eligibility, rotation, reminders, backups and alerts."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import telegram
from .models import Invitation, Notification, Profile, SimClock, Stock, Transfusion

REPLY_HOURS = 24
CHECKS = {72: 24, 24: 12}  # hours before transfusion -> hours allowed to reconfirm
GAP_DAYS = {"M": 90, "F": 120}
LOW_STOCK = 3


def now():
    clock, _ = SimClock.objects.get_or_create(pk=1)
    return timezone.now() + timedelta(hours=clock.offset_hours)


def notify(user, text, when=None, invite=None):
    Notification.objects.create(user=user, text=text, created=when or now())
    chat = getattr(getattr(user, "profile", None), "telegram_chat_id", "")
    if chat:
        invite_id = invite.id if invite else None
        transaction.on_commit(lambda: telegram.send(chat, text, invite_id))


def notify_staff(transfusion, text, when):
    users = {transfusion.patient.family}
    users.update(p.user for p in Profile.objects.filter(role="coordinator"))
    for user in users:
        notify(user, text, when)


def fmt(t):
    return timezone.localtime(t.due).strftime("%d %b, %I:%M %p")


def eligible(donor, on_date):
    """Enough gap since the last donation and no other booking close to this date."""
    gap = timedelta(days=GAP_DAYS.get(donor.sex, 120))
    if not donor.available:
        return False
    if donor.last_donation and on_date - donor.last_donation < gap:
        return False
    for inv in donor.invites.filter(status__in=Invitation.ACTIVE + ["donated"]).select_related("transfusion"):
        if inv.transfusion.status != "cancelled":
            if abs(on_date - timezone.localtime(inv.transfusion.due).date()) < gap:
                return False
    return True


def candidates(t):
    """Same-group donors not yet asked, in fair order. The blood bank still screens and matches."""
    on_date = timezone.localtime(t.due).date()
    pool = Profile.objects.filter(role="donor", blood_group=t.patient.blood_group).exclude(
        invites__transfusion=t)
    pool = [d for d in pool if eligible(d, on_date)]
    # fewest missed commitments first, then whoever was asked longest ago
    pool.sort(key=lambda d: (d.missed, d.last_invited.timestamp() if d.last_invited else 0, d.id))
    return pool


def fill(t, when):
    """Invite donors until invited + confirmed covers the units needed."""
    if t.status != "planned" or t.due <= when:
        return
    short = t.units - t.invites.filter(status__in=Invitation.ACTIVE).count()
    if short <= 0:
        return
    chosen = candidates(t)[:short]
    for donor in chosen:
        inv = Invitation.objects.create(
            transfusion=t, donor=donor, invited_at=when,
            reply_by=min(when + timedelta(hours=REPLY_HOURS), t.due))
        donor.last_invited = when
        donor.save(update_fields=["last_invited"])
        notify(donor.user, f"Can you donate {donor.blood_group} blood for a transfusion on {fmt(t)}? "
                           "Please reply within 24 hours.", when, inv)
    if len(chosen) < short and not t.shortage_flagged:
        t.shortage_flagged = True
        t.save(update_fields=["shortage_flagged"])
        notify_staff(t, f"Action needed: not enough eligible donors for {t.patient.name} on {fmt(t)}.", when)


def bank_stock(blood_group, when):
    """Each bank's units of this group. Figures older than 24 hours are marked stale."""
    rows = Stock.objects.filter(blood_group=blood_group).select_related("bank__user")
    return [{"bank": s.bank.name, "user": s.bank.user, "units": s.units,
             "stale": when - s.updated_at > timedelta(hours=24)} for s in rows]


def check_stock(t, when):
    """Once, 72 hours before: ask banks with old figures to update, and warn if stock looks short."""
    group = t.patient.blood_group
    rows = bank_stock(group, when)
    for row in rows:
        if row["stale"]:
            notify(row["user"], f"Please update your {group} stock. A transfusion is due on {fmt(t)}.", when)
    if sum(r["units"] for r in rows if not r["stale"]) < t.units:
        notify_staff(t, f"Recently updated bank stock of {group} is below {t.units} unit(s) "
                        f"for {t.patient.name} on {fmt(t)}. Please call the blood bank.", when)
    t.stock_checked = True
    t.save(update_fields=["stock_checked"])


def drop(inv, status, when, missed=False):
    inv.status, inv.check_by = status, None
    inv.save(update_fields=["status", "check_by"])
    if missed:
        inv.donor.missed += 1
        inv.donor.save(update_fields=["missed"])
    notify_staff(inv.transfusion, f"A donor for {inv.transfusion.patient.name} on {fmt(inv.transfusion)} "
                                  "dropped out. Looking for a backup.", when)


@transaction.atomic
def tick(when=None):
    """Apply every rule that is due at this moment."""
    when = when or now()
    for t in Transfusion.objects.filter(status="planned", due__gt=when).select_related("patient"):
        hours_left = (t.due - when).total_seconds() / 3600
        for inv in t.invites.filter(status__in=Invitation.ACTIVE).select_related("donor__user"):
            if inv.status == "invited":
                if when >= inv.reply_by:
                    drop(inv, "no_reply", when)
                continue
            if inv.check_by and when >= inv.check_by:
                drop(inv, "no_reply", when, missed=True)
                continue
            stage = 24 if hours_left <= 24 else 72 if hours_left <= 72 else 0
            if stage and inv.check_stage != stage and not inv.check_by:
                inv.check_stage = stage
                inv.check_by = min(when + timedelta(hours=CHECKS[stage]), t.due)
                inv.save(update_fields=["check_stage", "check_by"])
                notify(inv.donor.user, f"{stage}-hour check: are you still coming on {fmt(t)}?", when, inv)
        fill(t, when)
        if hours_left <= 72 and not t.stock_checked:
            check_stock(t, when)


def advance(hours):
    """Move simulated time forward one hour at a time so no deadline is skipped."""
    start = now()
    clock = SimClock.objects.get(pk=1)
    for h in range(1, hours + 1):
        tick(start + timedelta(hours=h))
    clock.offset_hours += hours
    clock.save()


@transaction.atomic
def reply(inv, yes):
    """Donor accepts, reconfirms, declines or cancels. Returns False if it is too late."""
    when, t = now(), inv.transfusion
    if inv.status not in Invitation.ACTIVE or t.status != "planned" or t.due <= when:
        return False
    deadline = inv.reply_by if inv.status == "invited" else inv.check_by
    if deadline and when >= deadline:
        return False
    if not yes:
        drop(inv, "declined" if inv.status == "invited" else "cancelled", when)
        fill(t, when)
        return True
    if inv.status == "invited":
        inv.status = "confirmed"
        # Someone who accepts close to the date has just confirmed for that window.
        hours_left = (t.due - when).total_seconds() / 3600
        inv.check_stage = 24 if hours_left <= 24 else 72 if hours_left <= 72 else 0
        notify_staff(t, f"{inv.donor.name} confirmed for {t.patient.name} on {fmt(t)}.", when)
    inv.check_by = None
    inv.save()
    return True


def coverage(t):
    invites = t.invites.all()
    confirmed = sum(1 for i in invites if i.status in ("confirmed", "donated"))
    waiting = sum(1 for i in invites if i.status == "invited")
    if confirmed >= t.units:
        return "green"
    return "amber" if confirmed + waiting >= t.units else "red"


def alert_donors(text, blood_group=None):
    """Shortage and camp alerts go only to eligible donors who are not already booked."""
    when = now()
    donors = Profile.objects.filter(role="donor")
    if blood_group:
        donors = donors.filter(blood_group=blood_group)
    count = 0
    for donor in donors:
        if eligible(donor, timezone.localtime(when).date()):
            notify(donor.user, text, when)
            count += 1
    return count
