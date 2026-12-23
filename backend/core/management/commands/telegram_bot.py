import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core import engine, telegram
from core.models import Invitation, Profile


class Command(BaseCommand):
    help = "Listen for Telegram messages and button presses."

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("Set TELEGRAM_BOT_TOKEN first (see README).")
        self.stdout.write("Bot running. Press Ctrl+C to stop.")
        offset = 0
        while True:
            result = telegram.call("getUpdates", {"offset": offset, "timeout": 25}, timeout=35)
            if not result:
                time.sleep(5)
                continue
            for update in result.get("result", []):
                offset = update["update_id"] + 1
                try:
                    self.handle_update(update)
                except Exception as exc:
                    self.stderr.write(f"Skipped an update: {type(exc).__name__}")

    def handle_update(self, update):
        if "message" in update:
            chat = str(update["message"]["chat"]["id"])
            parts = update["message"].get("text", "").split()
            profile = None
            if len(parts) == 2 and parts[0] == "/start":
                profile = Profile.objects.filter(telegram_code=parts[1]).first()
            if profile:
                Profile.objects.filter(telegram_chat_id=chat).update(telegram_chat_id="")
                profile.telegram_chat_id = chat
                profile.save(update_fields=["telegram_chat_id"])
                telegram.send(chat, "Linked. You will now get ThalCircle messages here.")
            else:
                telegram.send(chat, "Send: /start YOUR_CODE (the code is shown in the web app).")
        elif "callback_query" in update:
            query = update["callback_query"]
            invite_id, answer = query["data"].split(":")
            # only the donor who owns the invitation may answer it
            inv = Invitation.objects.filter(
                id=int(invite_id), donor__telegram_chat_id=str(query["from"]["id"])).first()
            ok = bool(inv) and engine.reply(inv, answer == "yes")
            telegram.call("answerCallbackQuery", {
                "callback_query_id": query["id"],
                "text": "Saved. Thank you." if ok else "This request is closed."})
