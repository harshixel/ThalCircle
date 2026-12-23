"""Small Telegram Bot API client. Does nothing if TELEGRAM_BOT_TOKEN is not set."""
import json
import logging
import urllib.request

from django.conf import settings

log = logging.getLogger(__name__)


def call(method, payload, timeout=5):
    if not settings.TELEGRAM_BOT_TOKEN:
        return None
    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.load(res)
    except Exception as exc:  # never log the URL: it contains the token
        log.warning("Telegram %s failed: %s", method, type(exc).__name__)
        return None


def send(chat_id, text, invite_id=None):
    payload = {"chat_id": chat_id, "text": text}
    if invite_id:
        payload["reply_markup"] = {"inline_keyboard": [[
            {"text": "Yes, I will come", "callback_data": f"{invite_id}:yes"},
            {"text": "I can't", "callback_data": f"{invite_id}:no"},
        ]]}
    call("sendMessage", payload)
