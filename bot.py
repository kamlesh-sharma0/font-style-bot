#!/usr/bin/env python3
"""
Telegram Font Style Bot - dependency free (Python stdlib only).

User bhejta hai:  "Hello"
Bot bhejta hai:   Bold, Italic, Script, Fraktur, Monospace, Upside-down,
                  Small-caps ... including "elegant serif" style me text.

Setup:
    export TELEGRAM_BOT_TOKEN="123456:AA..."
    python3 bot.py

Render/Web hosting ke liye ek chhota HTTP server bhi PORT par chalaya jata hai:
- GET  /            -> health check (Render ko "live" dikhane ke liye)
- POST /webhook     -> Telegram updates (webhook mode)

Webhook mode isliye ki free-tier sleep ke baad user ka message khud service ko
wake karta hai (long polling me service sone par reply ghanto late ho jata tha).
Webhook setup fail ho to polling fallback chal jata hai.
"""

from __future__ import annotations

import html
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

import db
import fonts
import text_editor as editor

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else ""
POLL_TIMEOUT = int(os.environ.get("POLL_TIMEOUT", "25"))
# Webhook mode: Telegram seedha is URL par updates bhejta hai -> sleep ke baad
# user ka message hi service ko wake karta hai (fast reply). "0" karne par polling.
WEBHOOK_MODE = os.environ.get("WEBHOOK_MODE", "1") != "0"
WEBHOOK_URL = os.environ.get(
    "TELEGRAM_WEBHOOK_URL", "https://font-style-bot.onrender.com/webhook"
).strip()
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
# owner ke liye pending flows (force-reply ke baad yahin aata hai)
pending_edit: dict[int, str] = {}
pending_add: set[int] = set()
pending_del: set[int] = set()
pending_broadcast: set[int] = set()
# bot ki bheji gayi messages -> reply karke wahi edit karne ke liye
tracked_msgs: dict[int, dict] = {}
# user ki aayi messages -> reply karke sirf usi user ko bhejne ke liye
incoming_msgs: dict[int, int] = {}
# owner ko gayi notification message -> asli user chat (notification pe reply = usse DM)
notification_msgs: dict[int, int] = {}


def can_edit(chat_id) -> bool:
    """Owner ya owner-dwara add kiye gaye editor texts edit kar sakte hain."""
    return chat_id == OWNER_ID or editor.is_editor(chat_id)


def deny(chat_id):
    """Non-owner ko ye bhi nahi batate ki owner option maujood hai."""
    return send_message(chat_id, editor.get_text("unknown"), parse_mode="HTML")


# ---------------------------------------------------------------------------
# Per-chat command scopes: owner / editor / public
# ---------------------------------------------------------------------------
PUBLIC_CMDS = [
    {"command": "start", "description": "Welcome message"},
    {"command": "styles", "description": "Saare 20 fonts"},
]
OWNER_CMDS = PUBLIC_CMDS + [
    {"command": "owner", "description": "Owner info (@KAMLESHMODZZ)"},
    {"command": "edit", "description": "Edit bot texts"},
    {"command": "users", "description": "Users/kitne messages/kitne editors"},
    {"command": "editors", "description": "Editors list"},
    {"command": "addeditor", "description": "Naya editor add karo"},
    {"command": "deleditor", "description": "Editor hatao"},
    {"command": "broadcast", "description": "Sab users ko message bhejo"},
]
EDITOR_CMDS = PUBLIC_CMDS + [
    {"command": "edit", "description": "Edit bot texts"},
]


def set_cmds(cmds, scope=None):
    params = {"commands": json.dumps(cmds)}
    if scope:
        params["scope"] = json.dumps(scope)
    return api("setMyCommands", params)


def apply_command_scopes():
    set_cmds(PUBLIC_CMDS)
    set_cmds(OWNER_CMDS, {"type": "chat", "chat_id": OWNER_ID})
    for e in editor.get_editors():
        set_cmds(EDITOR_CMDS, {"type": "chat", "chat_id": e["id"]})
    log.info("command scopes applied: owner + %d editors", len(editor.get_editors()))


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


def send_message(chat_id, text, reply_markup=None, parse_mode=None, slot=None):
    params = {"chat_id": chat_id, "text": text}
    if reply_markup is not None:
        params["reply_markup"] = json.dumps(reply_markup)
    if parse_mode:
        params["parse_mode"] = parse_mode
    res = api("sendMessage", params)
    # Reply-to-message se in-place edit ke liye har bot message track karte hain
    # Force-reply prompts ko track nahi karte (warna unpe reply edit mode me phans jati hai)
    force_reply = bool(reply_markup and reply_markup.get("force_reply"))
    if res.get("ok") and not force_reply:
        mid = res.get("result", {}).get("message_id")
        if mid:
            tracked_msgs[mid] = {"chat_id": chat_id, "slot": slot}
    return res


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
    db.save_user(chat_id, name, username, rec["count"], rec["last"])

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
    res = send_message(OWNER_ID, notify)
    if res.get("ok"):
        mid = res.get("result", {}).get("message_id")
        if mid:
            notification_msgs[mid] = chat_id


def users_report() -> str:
    eds = editor.get_editors()
    head = (
        f"📊 Total users: {db.user_count() if db.enabled() else len(seen_users)}\n"
        f"✏️ Total editors: {len(eds)}"
    )
    if not seen_users:
        return head + "\n\n👥 Abhi koi user nahi mila."
    lines = [head, "", "👥 Users (messages ke hisaab se):"]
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
        {"text": "👤 Owner", "callback_data": "owner"},
    ])
    return inline(rows)


def back_keyboard(_page: int = 0, is_owner=False, editor_access=False):
    row = [
        {"text": "◀ Saare fonts", "callback_data": "all"},
        {"text": "🔄 New text", "callback_data": "new"},
    ]
    if is_owner:
        row.append({"text": "👤 Owner", "callback_data": "owner"})  # SIRF owner
    rows = [row]
    if editor_access:
        rows.append([{"text": "✏️ Edit text", "callback_data": "edit:menu"}])
    return inline(rows)


# ---------------------------------------------------------------------------
# Message builders
# ---------------------------------------------------------------------------
# Welcome/owner/no_text/unknown ab owner-edit texts hain (text_editor.py)
# aur HTML parse_mode se bheje jate hain taaki Premium emoji render ho.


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


def all_keyboard(is_owner=False, editor_access=False):
    """Saare 20 styles ke buttons. Owner/Edit/Add-editor buttons sirf authorized ko."""
    rows = []
    for i in range(0, len(fonts.STYLES), 2):
        row = []
        for j in (i, i + 1):
            if j < len(fonts.STYLES):
                row.append({"text": f"{j + 1}. {fonts.STYLES[j][0]}", "callback_data": f"s:{j}"})
        rows.append(row)
    nav = [{"text": "🔄 New text", "callback_data": "new"}]
    if is_owner:
        nav.append({"text": "👤 Owner", "callback_data": "owner"})  # SIRF owner
    rows.append(nav)
    if editor_access:
        rows.append([{"text": "✏️ Edit text (Premium emoji)", "callback_data": "edit:menu"}])
    return inline(rows)


def send_all(chat_id, text, message_id=None, is_owner=False, editor_access=False):
    kb = all_keyboard(is_owner=is_owner, editor_access=editor_access)
    if message_id:
        return edit_message(chat_id, message_id, all_styles_text(text), kb)
    return send_message(chat_id, all_styles_text(text), kb)


def send_page(chat_id, page, message_id=None, parse_mode="Markdown"):
    total_pages = (len(fonts.STYLES) + PAGE_SIZE - 1) // PAGE_SIZE
    kb = page_keyboard(page, total_pages)
    if message_id:
        return edit_message(chat_id, message_id, page_text(page), kb, parse_mode)
    return send_message(chat_id, page_text(page), kb, parse_mode)


# ---------------------------------------------------------------------------
# Owner-only text editor (Premium emoji support)
# ---------------------------------------------------------------------------
SLOT_LABELS = {
    "welcome": "Welcome (/start)",
    "owner": "Owner (/owner)",
    "no_text": "Text na bheje par reply",
    "unknown": "Samajh na aaye par reply",
}


def edit_menu(chat_id, message_id=None, is_owner=False):
    rows = []
    for slot in editor.SLOTS:
        changed = editor.get_text(slot) != editor.DEFAULT_TEXTS.get(slot, "")
        flag = "✏️" if changed else "▫️"
        rows.append([{"text": f"{flag} {SLOT_LABELS[slot]}", "callback_data": f"edit:{slot}"}])
    if is_owner:
        # Ye extra option SIRF owner ko dikhta hai
        rows.append([
            {"text": "➕ Add editor", "callback_data": "owner:add"},
            {"text": "➖ Remove editor", "callback_data": "owner:del"},
        ])
        rows.append([{"text": "👥 Editors list", "callback_data": "owner:list"}])
    rows.append([{"text": "◀ Saare fonts", "callback_data": "all"}])
    txt = (
        "✏️ <b>Edit text</b> — ye option owner aur owner-dwara add kiye gaye "
        "editors hi dekh sakte hain.\n"
        "Jis slot ko badalna hai uspe tap karo. Naya text Telegram Premium emoji "
        "ke saath bhej sakte ho.\n\n"
        "💡 Agar bot ki kisi message me kami ho to usi message ko reply karke naya "
        "text bhejo — wo message wahi par edit ho jayegi."
    )
    if message_id:
        return edit_message(chat_id, message_id, txt, inline(rows), parse_mode="HTML")
    return send_message(chat_id, txt, inline(rows), parse_mode="HTML")


def edit_prompt(chat_id, slot):
    pending_edit[chat_id] = slot
    current = editor.get_text(slot)
    if len(current) > 500:
        current = current[:500] + "…"
    txt = (
        f"✏️ <b>{slot}</b> ka naya text bhejo.\n"
        "Premium emoji ke saath bhejo — main use save karke preview bhejunga.\n\n"
        f"Current:\n{current}"
    )
    return send_message(chat_id, txt, {"force_reply": True, "selective": True}, parse_mode="HTML")


def edit_preview(chat_id, slot):
    preview = editor.get_text(slot)
    if len(preview) > 2500:
        preview = preview[:2500] + "…"
    kb = inline([
        [{"text": "◀ Edit menu", "callback_data": "edit:menu"}],
        [{"text": "◀ Saare fonts", "callback_data": "all"}],
    ])
    return send_message(chat_id, "✅ Saved (preview):\n\n" + preview, kb, parse_mode="HTML", slot=slot)


def editors_report() -> str:
    eds = editor.get_editors()
    if not eds:
        return "👥 Abhi koi editor add nahi kiya gaya."
    lines = [f"👥 Editors ({len(eds)}) — owner ke alava:\n"]
    for i, e in enumerate(eds, 1):
        name = e.get("name") or "User"
        lines.append(f"{i}. {name} — ID: {e['id']} | since {e.get('added_at', '')}")
    return "\n".join(lines)


def resolve_user_id(arg: str):
    arg = arg.strip()
    if not arg:
        return None
    if arg.startswith("@"):
        res = api("getChat", {"chat_id": arg}, retries=1)
        if res.get("ok"):
            return res["result"].get("id")
        return None
    try:
        return int(arg)
    except ValueError:
        return None


def add_editor_flow(owner_chat, arg: str):
    uid = resolve_user_id(arg)
    if uid is None:
        send_message(owner_chat, "ID ya @username do. Jaise: <code>/addeditor 123456789</code>", parse_mode="HTML")
        return
    if uid == OWNER_ID:
        send_message(owner_chat, "Owner ke liye alag se add karne ki zarurat nahi hai.", parse_mode="HTML")
        return
    if editor.add_editor(uid):
        set_cmds(EDITOR_CMDS, {"type": "chat", "chat_id": uid})
        send_message(owner_chat, f"✅ Editor add ho gaya: <code>{uid}</code>", parse_mode="HTML")
        send_message(
            uid,
            "🎉 Tumhe is bot ke texts edit karne ki ijazat mil gayi hai. "
            "/edit bhejo ya Edit button dabao.\n\n"
            "💡Tip: Bot ki kisi bhi message ko reply karke bhi naya text bhej sakte ho — "
            "wo message wahi edit ho jayegi.",
            parse_mode="HTML",
        )
    else:
        send_message(owner_chat, f"Ye user pehle se editor hai: <code>{uid}</code>", parse_mode="HTML")


def remove_editor_flow(owner_chat, arg: str):
    uid = resolve_user_id(arg)
    if uid is None:
        send_message(owner_chat, "ID ya @username do. Jaise: <code>/deleditor 123456789</code>", parse_mode="HTML")
        return
    if editor.remove_editor(uid):
        set_cmds(PUBLIC_CMDS, {"type": "chat", "chat_id": uid})
        send_message(owner_chat, f"✅ Editor hata diya gaya: <code>{uid}</code>", parse_mode="HTML")
    else:
        send_message(owner_chat, f"Ye user editor list me nahi tha: <code>{uid}</code>", parse_mode="HTML")


def handle_edit_reply(msg):
    chat_id = msg["chat"]["id"]
    slot = pending_edit.pop(chat_id, None)
    if not slot:
        return
    raw = msg.get("text") or ""
    if not raw:
        send_message(chat_id, "Text khali hai, phir se try karo.", parse_mode="HTML")
        return
    html_text = editor.entities_to_html(raw, msg.get("entities") or [])
    editor.set_text(slot, html_text)
    log.info("owner edited slot %s (%d chars HTML)", slot, len(html_text))
    edit_preview(chat_id, slot)


# ---------------------------------------------------------------------------
# Broadcast / private reply helpers
# ---------------------------------------------------------------------------
def all_recipients() -> list[int]:
    ids = set(db.get_users().keys()) if db.enabled() else set(seen_users.keys())
    ids |= {e["id"] for e in editor.get_editors()}
    ids.discard(OWNER_ID)
    return sorted(ids)


def broadcast_to_all(html_text: str, sender_chat: int):
    ids = all_recipients()
    ok = fail = 0
    for uid in ids:
        res = send_message(uid, html_text, parse_mode="HTML")
        if res.get("ok"):
            ok += 1
        else:
            fail += 1
            log.warning("broadcast failed for %s", uid)
        time.sleep(0.05)  # Telegram flood control se bachne ke liye
    send_message(
        sender_chat,
        f"📢 Broadcast done — ✅ {ok} sent, ❌ {fail} failed (total {len(ids)} users).",
        parse_mode="HTML",
    )
    log.info("broadcast by %s: %d ok / %d failed", sender_chat, ok, fail)


def handle_reply_to_user(msg: dict) -> bool:
    """Owner/editor user ki message ko reply kare to sirf usi user ko DM jayega."""
    repl = msg.get("reply_to_message") or {}
    mid = repl.get("message_id")
    # notification pe reply = asli user ko DM; warna user ki message pe reply
    target = notification_msgs.get(mid) or incoming_msgs.get(mid)
    if not target:
        return False
    chat_id = msg["chat"]["id"]
    if not can_edit(chat_id) or target == chat_id or target == OWNER_ID:
        return False
    raw = (msg.get("text") or "").strip()
    if not raw:
        return False
    html_text = editor.entities_to_html(msg.get("text"), msg.get("entities") or [])
    res = send_message(target, html_text, parse_mode="HTML")
    if res.get("ok"):
        send_message(chat_id, f"✅ Reply bhej diya gaya: <code>{target}</code>", parse_mode="HTML")
    else:
        send_message(chat_id, "❌ Reply nahi bhej paaya.", parse_mode="HTML")
    log.info("private reply %s -> %s", chat_id, target)
    return True


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------
def handle_reply_edit(msg: dict) -> bool:
    """Bot ki kisi message ko reply karke usi message me naya text edit karo."""
    repl = msg.get("reply_to_message") or {}
    mid = repl.get("message_id")
    info = tracked_msgs.get(mid)
    if not info:
        return False
    chat_id = msg["chat"]["id"]
    if info.get("chat_id") != chat_id or not can_edit(chat_id):
        return False
    raw = (msg.get("text") or "").strip()
    if not raw:
        return False
    html_text = editor.entities_to_html(msg.get("text"), msg.get("entities") or [])
    slot = info.get("slot")
    if slot:
        editor.set_text(slot, html_text)
    kb = inline([
        [{"text": "◀ Edit menu", "callback_data": "edit:menu"}],
        [{"text": "◀ Saare fonts", "callback_data": "all"}],
    ])
    edit_message(chat_id, mid, "✅ Updated (reply se edit):\n\n" + html_text, kb, parse_mode="HTML")
    log.info("reply-edit message %s slot %s", mid, slot)
    return True


def handle_text(msg: dict):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text:
        return
    log.info("text from %s: %r", chat_id, text[:60])
    if msg.get("message_id"):
        incoming_msgs[msg["message_id"]] = chat_id
    record_and_notify(msg)

    # Broadcast force-reply flow
    if chat_id in pending_broadcast:
        pending_broadcast.discard(chat_id)
        broadcast_to_all(
            editor.entities_to_html(text, msg.get("entities") or []), chat_id
        )
        return

    # Owner ke add/remove-editor force-reply flows sabse pehle
    if chat_id in pending_add:
        pending_add.discard(chat_id)
        add_editor_flow(chat_id, text)
        return
    if chat_id in pending_del:
        pending_del.discard(chat_id)
        remove_editor_flow(chat_id, text)
        return

    # Owner/editor ka edit reply (force-reply ke baad) sabse pehle handle karo
    if can_edit(chat_id) and chat_id in pending_edit:
        handle_edit_reply(msg)
        return

    who = html.escape(msg.get("from", {}).get("first_name") or "User")
    is_owner = chat_id == OWNER_ID
    editor_access = can_edit(chat_id)

    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        if cmd == "/start":
            send_message(chat_id, editor.get_text("welcome", name=who, chat_id=chat_id), parse_mode="HTML", slot="welcome")
        elif cmd == "/owner":
            if is_owner:
                send_message(chat_id, editor.get_text("owner", owner_id=OWNER_ID), parse_mode="HTML", slot="owner")
            else:
                deny(chat_id)
        elif cmd == "/styles":
            user_texts[chat_id] = "Aa gaya bhai"
            send_all(chat_id, user_texts[chat_id], is_owner=is_owner, editor_access=editor_access)
        elif cmd == "/edit":
            if editor_access:
                edit_menu(chat_id, is_owner=is_owner)
            else:
                deny(chat_id)
        elif cmd in ("/addeditor", "/deleditor", "/editors"):
            if not is_owner:
                deny(chat_id)
            elif cmd == "/editors":
                send_message(chat_id, editors_report(), parse_mode="HTML")
            else:
                arg = text.split(maxsplit=1)[1] if len(text.split(maxsplit=1)) > 1 else ""
                if cmd == "/addeditor":
                    add_editor_flow(chat_id, arg)
                else:
                    remove_editor_flow(chat_id, arg)
        elif cmd == "/users":
            if is_owner:
                send_message(chat_id, users_report())
            else:
                deny(chat_id)
        elif cmd == "/broadcast":
            if not is_owner:
                deny(chat_id)
            else:
                parts = text.split(maxsplit=1)
                if len(parts) > 1 and parts[1].strip():
                    # command ke saath entity offsets shift ho jate hain, isliye yahan plain
                    broadcast_to_all(html.escape(parts[1].strip()), chat_id)
                else:
                    pending_broadcast.add(chat_id)
                    send_message(
                        chat_id,
                        f"📢 Broadcast — {len(all_recipients())} users ko message bhejna hai. "
                        "Jo message bhejna hai wo likho (Premium emoji ke saath).",
                        {"force_reply": True, "selective": True},
                        parse_mode="HTML",
                    )
        else:
            send_message(chat_id, editor.get_text("unknown", name=who, chat_id=chat_id), parse_mode="HTML", slot="unknown")
        return

    # Reply handlers COMMANDS/FLOWS KE BAAD (warna force-reply input edit ho jata hai)
    if msg.get("reply_to_message") and handle_reply_to_user(msg):
        return
    if msg.get("reply_to_message") and handle_reply_edit(msg):
        return

    # Plain text -> store + show ALL styles in one message
    user_texts[chat_id] = text
    send_all(chat_id, text, is_owner=is_owner, editor_access=editor_access)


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

    is_owner = chat_id == OWNER_ID
    editor_access = can_edit(chat_id)
    # Edit feature sirf owner/editor ke liye - defensive check (forged callback se guard)
    if data.startswith("edit"):
        if not editor_access:
            deny(chat_id)
            return
        if data == "edit:menu":
            edit_menu(chat_id, message_id=message_id, is_owner=is_owner)
        elif data.startswith("edit:"):
            slot = data.split(":", 1)[1]
            if slot in editor.SLOTS:
                edit_prompt(chat_id, slot)
        return

    # Owner-only editor management buttons
    if data.startswith("owner:"):
        if not is_owner:
            deny(chat_id)
            return
        if data == "owner:list":
            send_message(chat_id, editors_report(), parse_mode="HTML")
        elif data == "owner:add":
            pending_add.add(chat_id)
            send_message(
                chat_id,
                "➕ Naye editor ka <b>ID ya @username</b> bhejo.\n"
                "ID tumhe notification me milta hai (🆔 ID: ...).",
                {"force_reply": True, "selective": True},
                parse_mode="HTML",
            )
        elif data == "owner:del":
            pending_del.add(chat_id)
            send_message(
                chat_id,
                "➖ Hataane wale editor ka <b>ID ya @username</b> bhejo.",
                {"force_reply": True, "selective": True},
                parse_mode="HTML",
            )
        return

    text = user_texts.get(chat_id)
    if not text:
        send_message(chat_id, "Pehle text bhejo.", parse_mode="HTML")
        return

    if data.startswith("p:"):
        page = int(data.split(":")[1])
        send_page(chat_id, page, message_id=message_id)
    elif data.startswith("s:"):
        idx = int(data.split(":")[1])
        name, fn = fonts.STYLES[idx]
        out = fn(text)
        send_message(chat_id, out, reply_markup=back_keyboard(is_owner=is_owner, editor_access=editor_access))
    elif data == "all":
        # Ek hi message me saare fonts (20 alag messages se Telegram rate-limit
        # ki wajah se kuch fonts nahi dikhte the).
        send_all(chat_id, text, message_id=message_id, is_owner=is_owner, editor_access=editor_access)
    elif data == "new":
        user_texts.pop(chat_id, None)
        edit_message(chat_id, message_id, "✍️ Naya text bhejo.", parse_mode="HTML")
    elif data == "owner":
        if is_owner:
            send_message(chat_id, editor.get_text("owner", owner_id=OWNER_ID), parse_mode="HTML", slot="owner")
        else:
            deny(chat_id)


def handle_update(update: dict):
    if "message" in update:
        msg = update["message"]
        if msg.get("message_id"):
            incoming_msgs[msg["message_id"]] = msg["chat"]["id"]
        if "text" in msg:
            handle_text(msg)
        else:
            record_and_notify(msg)
            send_message(
                msg["chat"]["id"],
                editor.get_text("no_text", chat_id=msg["chat"]["id"]),
                parse_mode="HTML",
                slot="no_text",
            )
    elif "callback_query" in update:
        handle_callback(update["callback_query"])


# ---------------------------------------------------------------------------
# Tiny HTTP health server (for Render / hosting providers)
# ---------------------------------------------------------------------------
class Health(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _reply(self, code, body=b"ok"):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply(200)  # Render health check

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/webhook":
            self._reply(404, b"not found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            update = json.loads((self.rfile.read(length) if length else b"{}").decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            log.warning("webhook body parse failed: %s", exc)
            self._reply(400, b"bad request")
            return
        # Telegram ko turant 200 — warna retry/backoff se reply aur late hota hai.
        # Asli processing background me, taaki user ko jaldi jawab mile.
        self._reply(200)
        Thread(target=self._process, args=(update,), daemon=True).start()

    @staticmethod
    def _process(update):
        try:
            handle_update(update)
        except Exception as exc:  # noqa: BLE001
            log.exception("webhook handle_update failed: %s", exc)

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
def _startup_background():
    """Slow one-time setup (Neon DB + command scopes) — pehla reply block nahi karta."""
    try:
        db.init()
        seen_users.update(db.get_users())
        log.info(
            "DB loaded: %d users, %d editors (background)",
            len(seen_users), len(editor.get_editors()),
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("DB unavailable, local fallback: %s", exc)
    try:
        apply_command_scopes()
        log.info("command scopes applied (background)")
    except Exception as exc:  # noqa: BLE001
        log.warning("command scopes failed: %s", exc)


def _poll_loop():
    me = api("getMe", retries=1)
    if not me.get("ok"):
        log.error("getMe failed: %s", me.get("description"))
        sys.exit(1)
    log.info("Logged in as @%s", me["result"].get("username"))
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


def main():
    if not TOKEN:
        log.error("TELEGRAM_BOT_TOKEN env var missing. Bot nahi chal sakta.")
        sys.exit(1)

    # Pehle health server: cold boot me Render ko jaldi 200 dikta hai.
    # Slow DB/command-scope setup background me: pehla update turant process hota hai.
    start_health_server()
    Thread(target=_startup_background, daemon=True).start()

    if WEBHOOK_MODE:
        res = api(
            "setWebhook",
            {"url": WEBHOOK_URL, "drop_pending_updates": False},
            retries=2,
        )
        if res.get("ok"):
            log.info("Webhook live: %s", WEBHOOK_URL)
            log.info("Waiting for updates (webhook mode, fast replies)...")
            while True:
                time.sleep(3600)
        log.warning(
            "Webhook setup failed (%s) — polling fallback",
            res.get("description"),
        )
        api("deleteWebhook", {"drop_pending_updates": False}, retries=1)

    _poll_loop()


if __name__ == "__main__":
    main()
