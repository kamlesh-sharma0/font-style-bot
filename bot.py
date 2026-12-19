#!/usr/bin/env python3
"""
Telegram Font Style Bot - dependency free (Python stdlib only).

User bhejta hai:  "Hello"
Bot bhejta hai:   Bold, Italic, Script, Fraktur, Monospace, Upside-down,
                  Small-caps ... including "elegant serif" style me text.

Setup:
    export TELEGRAM_BOT_TOKEN="123456:AA..."
    python3 bot.py

Render/Web hosting ke liye ek chhota HTTP health server bhi PORT par chalaya
jata hai (default 8000) taaki service "live" dikhe. Polling hi asli kaam karta hai.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import fonts

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else ""
POLL_TIMEOUT = int(os.environ.get("POLL_TIMEOUT", "25"))
PAGE_SIZE = 5

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("fontbot")

# chat_id -> last text (callbacks ke liye)
user_texts: dict[int, str] = {}


# ---------------------------------------------------------------------------
# Telegram API helper
# ---------------------------------------------------------------------------
def api(method: str, params: dict | None = None, retries: int = 3):
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN set nahi hai")
    params = params or {}
    data = urllib.parse.urlencode(params).encode("utf-8")
    url = f"{API}/{method}"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "fontbot/1.0"})
            with urllib.request.urlopen(req, timeout=POLL_TIMEOUT + 10) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            if not body.get("ok"):
                log.warning("API %s error: %s", method, body.get("description"))
                return body
            return body
        except Exception as exc:  # noqa: BLE001
            log.warning("API %s attempt %d failed: %s", method, attempt + 1, exc)
            if attempt < retries - 1:
                time.sleep(1 + attempt)
    return {"ok": False, "description": "network error"}


def get_updates(offset: int | None):
    params = {"timeout": POLL_TIMEOUT, "offset": offset or 0}
    try:
        body = api("getUpdates", params, retries=1)
    except Exception as exc:  # noqa: BLE001
        log.warning("getUpdates failed: %s", exc)
        return []
    if not body.get("ok"):
        return []
    return body.get("result", [])


def send_message(chat_id, text, reply_markup=None, parse_mode=None):
    params = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        params["reply_markup"] = json.dumps(reply_markup)
    if parse_mode:
        params["parse_mode"] = parse_mode
    return api("sendMessage", params)


def edit_message(chat_id, message_id, text, reply_markup=None, parse_mode=None):
    params = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if reply_markup is not None:
        params["reply_markup"] = json.dumps(reply_markup)
    if parse_mode:
        params["parse_mode"] = parse_mode
    return api("editMessageText", params)


def answer(cb_id, text=None):
    params = {"callback_query_id": cb_id}
    if text:
        params["text"] = text
    return api("answerCallbackQuery", params)


# ---------------------------------------------------------------------------
# Keyboards
# ---------------------------------------------------------------------------
def inline(rows):
    return {"inline_keyboard": rows}


def page_keyboard(page: int, total_pages: int):
    start = page * PAGE_SIZE
    rows = []
    for i in range(start, min(start + PAGE_SIZE, len(fonts.STYLES))):
        rows.append([{"text": f"{i + 1}. {fonts.STYLES[i][0]}", "callback_data": f"s:{i}"}])
    nav = []
    if page > 0:
        nav.append({"text": "◀ Prev", "callback_data": f"p:{page - 1}"})
    if page < total_pages - 1:
        nav.append({"text": "Next ▶", "callback_data": f"p:{page + 1}"})
    nav.append({"text": "📋 All", "callback_data": "all"})
    rows.append(nav)
    rows.append([
        {"text": "🔄 New text", "callback_data": "new"},
        {"text": "ℹ️ Help", "callback_data": "help"},
    ])
    return inline(rows)


def back_keyboard(page: int):
    return inline([[
        {"text": "◀ Back to styles", "callback_data": f"p:{page}"},
        {"text": "📋 All", "callback_data": "all"},
    ]])


# ---------------------------------------------------------------------------
# Message builders
# ---------------------------------------------------------------------------
INTRO = (
    "✨ *Font Style Bot*\n\n"
    "Mujhe koi bhi text bhejo — main usse 20 alag Unicode fonts me badal ke bhejta hoon:\n"
    "• Elegant Serif, Script, Fraktur, Double-struck\n"
    "• Bold / Italic / Monospace / Sans\n"
    "• Small Caps, Upside Down, Circled, aur bahut kuch\n\n"
    "Bas text likho aur bhejo. Har style ko tap karke alag message me copy kar sakte ho.\n\n"
    "Commands: /start  /help  /styles  /about  /cancel"
)

HELP = (
    "📖 *Kaise use karein*\n\n"
    "1. Mujhe text bhejo (kuch bhi).\n"
    "2. Main 20 fonts ka list dikhata hoon — har page par 5.\n"
    "3. Kisi style ke button pe tap karo → wo style alag message me aata hai (long-press se copy).\n"
    "4. '📋 All' se sab styles ek-ek karke mil jate hain.\n"
    "5. '🔄 New text' se naya text bhejne ko kaha jata hai.\n\n"
    "ℹ️ Ye sirf Unicode hai — text kisi bhi app me copy-paste hota hai, image nahi."
)

ABOUT = (
    "🤖 *About*\n\n"
    "Font Style Bot — pure Python (stdlib) se bana, koi external dependency nahi.\n"
    "Unicode Mathematical Alphanumeric Symbols aur dusre Unicode blocks ka istemal.\n\n"
    "Owner setup: `TELEGRAM_BOT_TOKEN` env var me token daalo aur `python3 bot.py` chalao."
)


def page_text(page: int) -> str:
    start = page * PAGE_SIZE
    lines = ["🎨 *Choose a style* (tap to get it alone)\n"]
    for i in range(start, min(start + PAGE_SIZE, len(fonts.STYLES))):
        name, fn = fonts.STYLES[i]
        preview = fn("Aa gaya bhai")
        lines.append(f"*{i + 1}. {name}*\n{preview}\n")
    return "\n".join(lines)


def send_page(chat_id, page, message_id=None, parse_mode="Markdown"):
    total_pages = (len(fonts.STYLES) + PAGE_SIZE - 1) // PAGE_SIZE
    kb = page_keyboard(page, total_pages)
    if message_id:
        return edit_message(chat_id, message_id, page_text(page), kb, parse_mode)
    return send_message(chat_id, page_text(page), kb, parse_mode)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------
def handle_text(msg: dict):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text:
        return
    log.info("text from %s: %r", chat_id, text[:60])

    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        if cmd in ("/start", "/help"):
            send_message(chat_id, INTRO if cmd == "/start" else HELP, parse_mode="Markdown")
        elif cmd == "/styles":
            user_texts[chat_id] = "Aa gaya bhai"
            send_page(chat_id, 0)
        elif cmd == "/about":
            send_message(chat_id, ABOUT, parse_mode="Markdown")
        elif cmd == "/cancel":
            user_texts.pop(chat_id, None)
            send_message(chat_id, "✅ Cleared. Naya text bhejo.", parse_mode="Markdown")
        else:
            send_message(chat_id, "Samajh nahi aaya. /help dekho.", parse_mode="Markdown")
        return

    # Plain text -> store + show styles
    user_texts[chat_id] = text
    send_message(chat_id, f"✅ Text mil gaya: *{_esc(text[:40])}*", parse_mode="Markdown")
    send_page(chat_id, 0)


def _esc(s: str) -> str:
    return s.replace("_", "\\_").replace("*", "\\*").replace("`", "\\`")


def handle_callback(cb: dict):
    cb_id = cb["id"]
    data = cb.get("data", "")
    msg = cb.get("message") or {}
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")
    if chat_id is None:
        answer(cb_id)
        return
    answer(cb_id)

    text = user_texts.get(chat_id)
    if not text:
        send_message(chat_id, "Pehle text bhejo.", parse_mode="Markdown")
        return

    if data.startswith("p:"):
        page = int(data.split(":")[1])
        send_page(chat_id, page, message_id=message_id)
    elif data.startswith("s:"):
        idx = int(data.split(":")[1])
        name, fn = fonts.STYLES[idx]
        total_pages = (len(fonts.STYLES) + PAGE_SIZE - 1) // PAGE_SIZE
        page = idx // PAGE_SIZE
        out = f"{fn(text)}"
        send_message(chat_id, out, reply_markup=back_keyboard(page))
    elif data == "all":
        for name, styled in fonts.all_styles(text):
            send_message(chat_id, f"{name}: {styled}")
    elif data == "new":
        user_texts.pop(chat_id, None)
        edit_message(chat_id, message_id, "✍️ Naya text bhejo.", parse_mode="Markdown")
    elif data == "help":
        send_message(chat_id, HELP, parse_mode="Markdown")


def handle_update(update: dict):
    if "message" in update:
        msg = update["message"]
        if "text" in msg:
            handle_text(msg)
        else:
            send_message(
                msg["chat"]["id"],
                "Mujhe text bhejo (photo/sticker nahi).",
                parse_mode="Markdown",
            )
    elif "callback_query" in update:
        handle_callback(update["callback_query"])


# ---------------------------------------------------------------------------
# Tiny HTTP health server (for Render / hosting providers)
# ---------------------------------------------------------------------------
class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


def start_health_server():
    port = int(os.environ.get("PORT", "8000"))
    try:
        server = ThreadingHTTPServer(("0.0.0.0", port), Health)
        Thread(target=server.serve_forever, daemon=True).start()
        log.info("Health server on port %s", port)
    except Exception as exc:  # noqa: BLE001
        log.warning("Health server nahi chal paya: %s", exc)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main():
    if not TOKEN:
        log.error("TELEGRAM_BOT_TOKEN env var missing. Bot nahi chal sakta.")
        sys.exit(1)
    me = api("getMe", retries=1)
    if me.get("ok"):
        log.info("Logged in as @%s", me["result"].get("username"))
    else:
        log.error("getMe failed: %s", me.get("description"))
        sys.exit(1)

    start_health_server()
    log.info("Polling started...")
    offset = None
    while True:
        updates = get_updates(offset)
        for upd in updates:
            offset = upd["update_id"] + 1
            try:
                handle_update(upd)
            except Exception as exc:  # noqa: BLE001
                log.exception("handle_update failed: %s", exc)


if __name__ == "__main__":
    main()
