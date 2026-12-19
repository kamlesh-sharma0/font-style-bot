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

import db

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "bot_texts.json")
EDITORS_STORE = os.path.join(HERE, "bot_editors.json")

SLOTS = ["welcome", "owner", "no_text", "unknown"]

DEFAULT_TEXTS = {
    "welcome": (
        "✨ <b>Font Style Bot</b>\n\n"
        "Mujhe koi bhi text bhejo — main usse 20 alag Unicode fonts me badal ke "
        "SAB EK HI MESSAGE ME bhej deta hoon.\n\n"
        "Commands: /start  /styles"
    ),
    "owner": (
        "👤 <b>Owner</b>\n\n"
        "📛 @KAMLESHMODZZ\n"
        "🆔 Telegram ID: <code>{owner_id}</code>\n\n"
        "Kisi bhi madad ya request ke liye owner se rabta karein: @KAMLESHMODZZ"
    ),
    "no_text": "Mujhe text bhejo (photo/sticker nahi).",
    "unknown": "Samajh nahi aaya. /start ya /styles try karo.",
}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
def _load() -> dict:
    data = {}
    try:
        with open(STORE, encoding="utf-8") as f:
            local = json.load(f)
        if isinstance(local, dict):
            data.update(local)
    except Exception:  # noqa: BLE001
        pass
    if db.enabled():
        data.update(db.get_texts())  # DB local se up-to-date
    return data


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
    db.save_text(slot, html_text)


def reset_text(slot: str):
    data = _load()
    data.pop(slot, None)
    _save(data)
    db.delete_text(slot)


# ---------------------------------------------------------------------------
# Editor access list (owner hi isko manage karta hai)
# ---------------------------------------------------------------------------
def get_editors() -> list[dict]:
    if db.enabled():
        return db.get_editors()
    try:
        with open(EDITORS_STORE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:  # noqa: BLE001
        return []


def _save_editors(data: list[dict]):
    with open(EDITORS_STORE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_editor(user_id: int) -> bool:
    return any(e.get("id") == user_id for e in get_editors())


def add_editor(user_id: int, name: str = "") -> bool:
    data = get_editors()
    if is_editor(user_id):
        return False
    added = __import__("time").strftime("%Y-%m-%d %H:%M")
    data.append({"id": user_id, "name": name, "added_at": added})
    _save_editors(data)
    db.add_editor(user_id, name)
    return True


def remove_editor(user_id: int) -> bool:
    data = get_editors()
    new = [e for e in data if e.get("id") != user_id]
    if len(new) == len(data):
        return False
    _save_editors(new)
    db.remove_editor(user_id)
    return True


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
