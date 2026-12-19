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
import urllib.error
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
# Owner ko har nayi message ki notification yahin jati hai
OWNER_ID = int(os.environ.get("OWNER_CHAT_ID", "8607810430"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("fontbot")

# chat_id -> last text (callbacks ke liye)
user_texts: dict[int, str] = {}
# chat_id -> {name, username, count, last} - "kaun kaun bot use karta hai"
seen_users: dict[int, dict] = {}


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
        except urllib.error.HTTPError as exc:
            # Telegram flood control: 429 ke saath retry_after seconds milte hain.
            # Purane "20 alag messages" wale flow me yahi reason tha ki kuch fonts nahi dikhte the.
            wait = 1 + attempt
            try:
                err = json.loads(exc.read().decode("utf-8"))
                wait = max(wait, int(err.get("parameters", {}).get("retry_after", wait)) + 1)
            except Exception:  # noqa: BLE001
                pass
            log.warning("API %s HTTP %d, retry in %ss", method, exc.code, wait)
            if exc.code == 429 and attempt < retries - 1:
                time.sleep(wait)
                continue
            if attempt < retries - 1 and exc.code >= 500:
                time.sleep(wait)
                continue
            return {"ok": False, "description": f"HTTP {exc.code}"}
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
# Owner notification / user tracking
# ---------------------------------------------------------------------------
def record_and_notify(msg: dict):
    """Har user message ka owner ko notification + 'kaun kaun use karta hai' tracking."""
    chat_id = msg["chat"]["id"]
    if chat_id == OWNER_ID:
        return  # owner ki apni messages se loop/s spam nahi

    first = msg.get("from", {}).get("first_name") or msg["chat"].get("first_name") or "User"
    last = msg.get("from", {}).get("last_name") or ""
    username = msg.get("from", {}).get("username") or ""
    name = f"{first} {last}".strip()

    rec = seen_users.setdefault(chat_id, {"name": name, "username": username, "count": 0, "last": ""})
    rec["name"] = name
    rec["username"] = username or rec.get("username", "")
    rec["count"] += 1
    rec["last"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

    text = msg.get("text") or ""
    if not text:
        kind = next((k for k in ("photo", "video", "sticker", "document", "audio", "voice", "location", "contact") if k in msg), "other")
        text = f"[{kind}]"
    if len(text) > 300:
        text = text[:300] + "…"

    who = f"{name}"
    if username:
        who += f" (@{username})"
    notify = (
        f"🔔 Bot message\n"
        f"👤 {who}\n"
        f"🆔 ID: {chat_id}\n"
        f"💬 {text}\n"
        f"📊 Total messages: {rec['count']}"
    )
    send_message(OWNER_ID, notify)


def users_report() -> str:
    if not seen_users:
        return "👥 Abhi koi user nahi mila."
    lines = [f"👥 Bot users ({len(seen_users)})\n"]
    for i, (cid, rec) in enumerate(sorted(seen_users.items(), key=lambda kv: -kv[1]["count"]), 1):
        u = f" (@{rec['username']})" if rec.get("username") else ""
        lines.append(f"{i}. {rec['name']}{u}\n   ID: {cid} | messages: {rec['count']} | last: {rec['last']}")
    return "\n".join(lines)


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


def back_keyboard(_page: int = 0):
    return inline([[
        {"text": "◀ Saare fonts", "callback_data": "all"},
        {"text": "🔄 New text", "callback_data": "new"},
    ]])


# ---------------------------------------------------------------------------
# Message builders
# ---------------------------------------------------------------------------
INTRO = (
    "✨ *Font Style Bot*\n\n"
    "Mujhe koi bhi text bhejo — main usse 20 alag Unicode fonts me badal ke, "
    "SAB EK HI MESSAGE ME bhej deta hoon:\n"
    "• Elegant Serif, Script, Fraktur, Double-struck\n"
    "• Bold / Italic / Monospace / Sans\n"
    "• Small Caps, Upside Down, Circled, aur bahut kuch\n\n"
    "Har style ke button pe tap karke uska poora text alag message me copy kar sakte ho.\n\n"
    "Commands: /start  /help  /styles  /about  /cancel\n"
    "Owner: /users (kaun kaun bot use kar raha hai)"
)

HELP = (
    "📖 *Kaise use karein*\n\n"
    "1. Mujhe text bhejo (kuch bhi).\n"
    "2. Main SAARE 20 fonts ek hi message me dikhata hoon — kuch bhi chhupa nahi.\n"
    "3. Kisi style ke button pe tap karo → wo style POORA text ke saath alag message me aata hai "
    "(long-press → Copy).\n"
    "4. '🔄 New text' se naya text bhejne ko kaha jata hai.\n\n"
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


def all_styles_text(text: str) -> str:
    """Saare 20 styles EK message me. Preview truncate kiya jata hai taaki
    Telegram ki 4096-character limit ke andar rahe."""
    max_chars = 160  # per style preview (20 * 160 ~ 3200 + labels < 4096)
    lines = [f"✨ Saare {len(fonts.STYLES)} fonts ek saath:\n"]
    for i, (name, fn) in enumerate(fonts.STYLES, 1):
        styled = fn(text)
        if len(styled) > max_chars:
            styled = styled[:max_chars] + "…"
        lines.append(f"{i}. {name}\n{styled}\n")
    lines.append("\n👇 Kisi bhi style ke button pe tap karo — uska POORA text alag message me milega (long-press → Copy).")
    return "\n".join(lines)


def all_keyboard():
    """Saare 20 styles ke buttons, 2 per row."""
    rows = []
    for i in range(0, len(fonts.STYLES), 2):
        row = []
        for j in (i, i + 1):
            if j < len(fonts.STYLES):
                row.append({"text": f"{j + 1}. {fonts.STYLES[j][0]}", "callback_data": f"s:{j}"})
        rows.append(row)
    rows.append([
        {"text": "🔄 New text", "callback_data": "new"},
        {"text": "ℹ️ Help", "callback_data": "help"},
    ])
    return inline(rows)


def send_all(chat_id, text, message_id=None):
    if message_id:
        return edit_message(chat_id, message_id, all_styles_text(text), all_keyboard())
    return send_message(chat_id, all_styles_text(text), all_keyboard())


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
    record_and_notify(msg)

    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        if cmd in ("/start", "/help"):
            send_message(chat_id, INTRO if cmd == "/start" else HELP, parse_mode="Markdown")
        elif cmd == "/styles":
            user_texts[chat_id] = "Aa gaya bhai"
            send_all(chat_id, user_texts[chat_id])
        elif cmd == "/about":
            send_message(chat_id, ABOUT, parse_mode="Markdown")
        elif cmd == "/users":
            if chat_id == OWNER_ID:
                send_message(chat_id, users_report())
            else:
                send_message(chat_id, "Ye command sirf owner ke liye hai.")
        elif cmd == "/cancel":
            user_texts.pop(chat_id, None)
            send_message(chat_id, "✅ Cleared. Naya text bhejo.", parse_mode="Markdown")
        else:
            send_message(chat_id, "Samajh nahi aaya. /help dekho.", parse_mode="Markdown")
        return

    # Plain text -> store + show ALL styles in one message
    user_texts[chat_id] = text
    send_all(chat_id, text)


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
        out = fn(text)
        send_message(chat_id, out, reply_markup=back_keyboard())
    elif data == "all":
        # Ek hi message me saare fonts (20 alag messages se Telegram rate-limit
        # ki wajah se kuch fonts nahi dikhte the).
        send_all(chat_id, text, message_id=message_id)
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
            record_and_notify(msg)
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
