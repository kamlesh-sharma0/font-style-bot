#!/usr/bin/env python3
"""
db.py - Neon Postgres persistence over SQL-over-HTTP (stdlib only).

Render free filesystem ephemeral hoti hai, isliye users/editors/texts DB me
save karte hain. DB unavailable ho to caller local JSON fallback ka istemal karta hai.

Env: NEON_DATABASE_URL = postgresql://user:pass@host/db
"""

from __future__ import annotations

import json
import os
import urllib.request

URL = os.environ.get("NEON_DATABASE_URL", "").strip()


def enabled() -> bool:
    return bool(URL)


def sql(query: str, params: list | None = None):
    if not enabled():
        return None
    host = URL.split("@", 1)[1].split("/", 1)[0]
    payload = json.dumps({"query": query, "params": params or []}).encode("utf-8")
    req = urllib.request.Request(
        f"https://{host}/sql",
        data=payload,
        headers={
            "Neon-Connection-String": URL,
            "Content-Type": "application/json",
            "Neon-Raw-Text-Output": "true",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def init():
    if not enabled():
        return
    for q in (
        "CREATE TABLE IF NOT EXISTS bot_users "
        "(chat_id BIGINT PRIMARY KEY, name TEXT, username TEXT, "
        "msg_count INTEGER DEFAULT 0, last_seen TEXT)",
        "CREATE TABLE IF NOT EXISTS bot_editors "
        "(chat_id BIGINT PRIMARY KEY, name TEXT, added_at TEXT)",
        "CREATE TABLE IF NOT EXISTS bot_texts (slot TEXT PRIMARY KEY, html TEXT)",
    ):
        sql(q)


def rows(query: str, params: list | None = None) -> list[dict]:
    try:
        d = sql(query, params)
        return d.get("rows", []) if d else []
    except Exception:  # noqa: BLE001
        return []


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
def save_user(chat_id: int, name: str, username: str, msg_count: int, last_seen: str):
    try:
        sql(
            "INSERT INTO bot_users (chat_id, name, username, msg_count, last_seen) "
            "VALUES ($1,$2,$3,$4,$5) "
            "ON CONFLICT (chat_id) DO UPDATE SET name=EXCLUDED.name, "
            "username=EXCLUDED.username, msg_count=EXCLUDED.msg_count, "
            "last_seen=EXCLUDED.last_seen",
            [str(chat_id), name, username, str(msg_count), last_seen],
        )
    except Exception:  # noqa: BLE001
        pass


def get_users() -> dict[int, dict]:
    out = {}
    for r in rows("SELECT chat_id, name, username, msg_count, last_seen FROM bot_users"):
        try:
            out[int(r["chat_id"])] = {
                "name": r.get("name") or "User",
                "username": r.get("username") or "",
                "count": int(r.get("msg_count") or 0),
                "last": r.get("last_seen") or "",
            }
        except (ValueError, TypeError):
            continue
    return out


def user_count() -> int:
    r = rows("SELECT COUNT(*)::text AS n FROM bot_users")
    return int(r[0]["n"]) if r else 0


# ---------------------------------------------------------------------------
# Editors
# ---------------------------------------------------------------------------
def add_editor(chat_id: int, name: str = ""):
    import time

    try:
        sql(
            "INSERT INTO bot_editors (chat_id, name, added_at) VALUES ($1,$2,$3) "
            "ON CONFLICT (chat_id) DO NOTHING",
            [str(chat_id), name, time.strftime("%Y-%m-%d %H:%M")],
        )
    except Exception:  # noqa: BLE001
        pass


def remove_editor(chat_id: int):
    try:
        sql("DELETE FROM bot_editors WHERE chat_id=$1", [str(chat_id)])
    except Exception:  # noqa: BLE001
        pass


def get_editors() -> list[dict]:
    out = []
    for r in rows("SELECT chat_id, name, added_at FROM bot_editors"):
        try:
            out.append({
                "id": int(r["chat_id"]),
                "name": r.get("name") or "User",
                "added_at": r.get("added_at") or "",
            })
        except (ValueError, TypeError):
            continue
    return out


def editor_count() -> int:
    r = rows("SELECT COUNT(*)::text AS n FROM bot_editors")
    return int(r[0]["n"]) if r else 0


# ---------------------------------------------------------------------------
# Edited texts
# ---------------------------------------------------------------------------
def save_text(slot: str, html_text: str):
    try:
        sql(
            "INSERT INTO bot_texts (slot, html) VALUES ($1,$2) "
            "ON CONFLICT (slot) DO UPDATE SET html=EXCLUDED.html",
            [slot, html_text],
        )
    except Exception:  # noqa: BLE001
        pass


def delete_text(slot: str):
    try:
        sql("DELETE FROM bot_texts WHERE slot=$1", [slot])
    except Exception:  # noqa: BLE001
        pass


def get_texts() -> dict[str, str]:
    return {r["slot"]: r.get("html") or "" for r in rows("SELECT slot, html FROM bot_texts")}
