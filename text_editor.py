#!/usr/bin/env python3
"""
text_editor.py - owner-only editable bot texts with Telegram Premium emoji support.

Telegram custom (Premium) emoji message me `entities` me `custom_emoji` type ke
saath aati hai (`custom_emoji_id`). Hum usse HTML me
`<tg-emoji emoji-id="...">fallback</tg-emoji>` karke store karte hain aur jab bhejte
hain to `parse_mode=HTML` se asli custom emoji render hoti hai.

Zaroori: Bot API ke mutabik custom emoji tab dikhti hai jab bot owner ke paas
Telegram Premium ho aur bot direct private/group chat me message bheje.
Jin clients me support nahi hai wahan fallback emoji dikhega.
"""

from __future__ import annotations

import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "bot_texts.json")

SLOTS = ["welcome", "help", "about", "no_text", "unknown"]

DEFAULT_TEXTS = {
    "welcome": (
        "✨ <b>Font Style Bot</b>\n\n"
        "Mujhe koi bhi text bhejo — main usse 20 alag Unicode fonts me badal ke "
        "SAB EK HI MESSAGE ME bhej deta hoon.\n\n"
        "Commands: /start  /help  /styles  /about  /cancel\n"
        "Owner: /edit  /users"
    ),
    "help": (
        "📖 <b>Kaise use karein</b>\n\n"
        "1. Mujhe text bhejo (kuch bhi).\n"
        "2. Main <b>SAARE 20 fonts ek hi message me</b> dikhata hoon.\n"
        "3. Kisi style ke button pe tap karo → uska poora text alag message me "
        "milega (long-press → Copy).\n"
        "4. '🔄 New text' se naya text.\n\n"
        "ℹ️ Ye sirf Unicode hai — kisi bhi app me copy-paste hota hai."
    ),
    "about": (
        "🤖 <b>About</b>\n\n"
        "Font Style Bot — pure Python (stdlib) se bana, koi dependency nahi.\n"
        "Unicode Mathematical Alphanumeric Symbols ka istemal.\n\n"
        "Owner: /edit se texts badal sakte hain (Premium emoji ke saath)."
    ),
    "no_text": "Mujhe text bhejo (photo/sticker nahi).",
    "unknown": "Samajh nahi aaya. /help dekho.",
}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
def _load() -> dict:
    try:
        with open(STORE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save(data: dict):
    with open(STORE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_text(slot: str, **params) -> str:
    raw = _load().get(slot, DEFAULT_TEXTS.get(slot, ""))
    for k, v in params.items():
        raw = raw.replace("{" + k + "}", str(v))
    return raw


def set_text(slot: str, html_text: str):
    if slot not in SLOTS:
        raise ValueError(f"unknown slot: {slot}")
    data = _load()
    data[slot] = html_text
    _save(data)


def reset_text(slot: str):
    data = _load()
    data.pop(slot, None)
    _save(data)


# ---------------------------------------------------------------------------
# Telegram entities -> safe HTML
# ---------------------------------------------------------------------------
def _utf16_to_py(text: str, utf16_offset: int) -> int:
    """Telegram entity offsets UTF-16 units me hote hain; Python indices code-point
    hote hain. Astral emoji (jaise 😀) 2 UTF-16 units = 1 Python char."""
    units = 0
    for i, ch in enumerate(text):
        if units >= utf16_offset:
            return i
        units += 2 if ord(ch) > 0xFFFF else 1
    return len(text)


_SIMPLE_TAGS = {
    "bold": ("<b>", "</b>"),
    "italic": ("<i>", "</i>"),
    "underline": ("<u>", "</u>"),
    "strikethrough": ("<s>", "</s>"),
    "spoiler": ("<tg-spoiler>", "</tg-spoiler>"),
    "code": ("<code>", "</code>"),
    "pre": ("<pre>", "</pre>"),
}


def entities_to_html(text: str, entities: list | None) -> str:
    """Entities ko HTML me convert karta hai. Overlapping formatting entities skip
    ki jati hain taaki HTML valid rahe; custom emoji hamesha pehle liye jate hain."""
    events: dict[int, list[str]] = {}
    accepted: list[tuple[int, int]] = []

    def add(pos: int, tag: str):
        events.setdefault(pos, []).append(tag)

    ordered = sorted(
        entities or [],
        key=lambda e: (
            0 if e.get("type") == "custom_emoji" else 1,
            e.get("offset", 0),
            e.get("length", 0),
        ),
    )
    for ent in ordered:
        start = _utf16_to_py(text, ent.get("offset", 0))
        end = _utf16_to_py(text, ent.get("offset", 0) + ent.get("length", 0))
        if end <= start:
            continue
        # overlap check
        if any(not (end <= a or start >= b) for a, b in accepted):
            continue
        accepted.append((start, end))

        typ = ent.get("type")
        if typ == "custom_emoji":
            eid = html.escape(str(ent.get("custom_emoji_id", "")), quote=True)
            add(start, f'<tg-emoji emoji-id="{eid}">')
            add(end, "</tg-emoji>")
        elif typ in _SIMPLE_TAGS:
            op, cl = _SIMPLE_TAGS[typ]
            add(start, op)
            add(end, cl)
        elif typ == "text_link":
            url = html.escape(str(ent.get("url", "")), quote=True)
            add(start, f'<a href="{url}">')
            add(end, "</a>")

    out = []
    for i, ch in enumerate(text):
        for tag in events.get(i, []):
            out.append(tag)
        out.append(html.escape(ch, quote=False))
    for tag in events.get(len(text), []):
        out.append(tag)
    return "".join(out)
