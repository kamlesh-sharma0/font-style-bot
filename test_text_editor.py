#!/usr/bin/env python3
"""Token-free tests for owner-only text editor + Premium emoji -> HTML."""
import json
import os
import tempfile

import bot
import text_editor as editor

calls = []
_counter = [0]


def fake_api(m, p=None, retries=3):
    calls.append((m, p))
    _counter[0] += 1
    return {"ok": True, "result": {"message_id": 2000 + _counter[0]}}


bot.api = fake_api
bot.tracked_msgs.clear()

tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
tmp.close()
os.unlink(tmp.name)
editor.STORE = tmp.name
tmp2 = tempfile.NamedTemporaryFile(suffix="_editors.json", delete=False)
tmp2.close()
os.unlink(tmp2.name)
editor.EDITORS_STORE = tmp2.name
bot.seen_users.clear()
bot.user_texts.clear()
bot.pending_edit.clear()

# --- UTF-16 offsets + custom emoji -----------------------------------------
# "A😀B": A=0..1, 😀=1..3 (UTF-16), B=3..4 -> Python indices 0,1,2
ents = [
    {"type": "custom_emoji", "offset": 1, "length": 2, "custom_emoji_id": "98765"},
    {"type": "bold", "offset": 3, "length": 1},
]
out = editor.entities_to_html("A😀B", ents)
assert out == 'A<tg-emoji emoji-id="98765">😀</tg-emoji><b>B</b>', out

# escaping aur text_link
out2 = editor.entities_to_html(
    "<b> & hi",
    [{"type": "text_link", "offset": 0, "length": 2, "url": "https://x.com/?a=1&b=2"}],
)
assert out2.startswith('<a href="https://x.com/?a=1&amp;b=2">'), out2
assert "&lt;" in out2 and "&gt;" in out2 and "&amp;" in out2

# welcome me owner tools ka koi zikr nahi (dusre users ko dikhna nahi chahiye)
assert "/edit" not in editor.DEFAULT_TEXTS["welcome"]
assert "/users" not in editor.DEFAULT_TEXTS["welcome"]
assert "/editors" not in editor.DEFAULT_TEXTS["welcome"]

# --- non-owner ko edit button nahi dikhta ---------------------------------
bot.handle_text({"chat": {"id": 55}, "from": {"id": 55, "first_name": "User"}, "text": "hello"})
kb = json.loads([c for c in calls if c[0] == "sendMessage"][-1][1]["reply_markup"])
assert not any(b.get("callback_data", "").startswith(("edit", "owner"))
               for row in kb["inline_keyboard"] for b in row)

# --- owner-only /edit + button ---------------------------------------------
bot.handle_text({"chat": {"id": 55}, "from": {"id": 55}, "text": "/edit"})
assert "Samajh nahi aaya" in [c for c in calls if c[0] == "sendMessage"][-1][1]["text"]

bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID, "first_name": "Owner"}, "text": "/styles"})
kb = json.loads([c for c in calls if c[0] == "sendMessage"][-1][1]["reply_markup"])
assert any(b.get("callback_data") == "edit:menu" for row in kb["inline_keyboard"] for b in row)

bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "/edit"})
menu = [c for c in calls if c[0] == "sendMessage"][-1][1]
assert "edit:welcome" in json.dumps(menu.get("reply_markup"))

# forged callback from non-owner is rejected
n = len(calls)
bot.handle_callback({"id": "cb0", "data": "edit:welcome",
                     "message": {"chat": {"id": 55}, "message_id": 1}})
assert "Samajh nahi aaya" in [c for c in calls[n:] if c[0] == "sendMessage"][0][1]["text"]

# --- edit flow: menu -> force reply -> save Premium emoji text -------------
bot.handle_callback({"id": "cb1", "data": "edit:welcome",
                     "message": {"chat": {"id": bot.OWNER_ID}, "message_id": 2}})
assert bot.pending_edit[bot.OWNER_ID] == "welcome"
prompt = [c for c in calls if c[0] == "sendMessage"][-1][1]
assert json.loads(prompt["reply_markup"]).get("force_reply") is True

new_text = "Welcome 😀 Premium"
bot.handle_text({
    "chat": {"id": bot.OWNER_ID},
    "from": {"id": bot.OWNER_ID, "first_name": "Owner"},
    "text": new_text,
    "entities": [
        {"type": "custom_emoji", "offset": 8, "length": 2, "custom_emoji_id": "55511"},
        {"type": "bold", "offset": 0, "length": 7},
    ],
})
assert bot.OWNER_ID not in bot.pending_edit
saved = editor.get_text("welcome")
assert '<tg-emoji emoji-id="55511">' in saved, saved
assert "<b>Welcome</b> " in saved, saved

# /start now uses saved text with HTML parse_mode
n = len(calls)
bot.handle_text({"chat": {"id": 55}, "from": {"id": 55}, "text": "/start"})
start = [c for c in calls[n:] if c[0] == "sendMessage" and c[1]["chat_id"] == 55][0][1]
assert start["text"] == saved and start.get("parse_mode") == "HTML"

# reset to default
# reply karke bot message ko wahi edit karo
mid = 2345
bot.tracked_msgs[mid] = {"chat_id": bot.OWNER_ID, "slot": "welcome"}
n = len(calls)
bot.handle_text({
    "chat": {"id": bot.OWNER_ID},
    "from": {"id": bot.OWNER_ID, "first_name": "Owner"},
    "text": "Direct reply se naya welcome",
    "reply_to_message": {"message_id": mid},
})
edits = [c for c in calls[n:] if c[0] == "editMessageText"]
assert edits and edits[0][1]["message_id"] == mid
assert "Direct reply" in edits[0][1]["text"]
assert "Direct reply" in editor.get_text("welcome")

# non-owner reply se edit nahi hota
n = len(calls)
bot.handle_text({
    "chat": {"id": 55}, "from": {"id": 55}, "text": "hack",
    "reply_to_message": {"message_id": mid},
})
assert not [c for c in calls[n:] if c[0] == "editMessageText"]

# /editreset ab maujood nahi - aam unknown reply milta hai
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "/editreset welcome"})
assert "Samajh nahi aaya" in [c for c in calls if c[0] == "sendMessage"][-1][1]["text"]

# --- owner-only editor management ------------------------------------------
bot.handle_text({"chat": {"id": 777}, "from": {"id": 777}, "text": "/edit"})
assert "Samajh nahi aaya" in [c for c in calls if c[0] == "sendMessage"][-1][1]["text"]

# button flow: ➕ Add editor -> force reply -> ID bhejo
bot.handle_callback({"id": "cbadd", "data": "owner:add",
                     "message": {"chat": {"id": bot.OWNER_ID}, "message_id": 90}})
assert bot.OWNER_ID in bot.pending_add
pr = [c for c in calls if c[0] == "sendMessage"][-1][1]
assert json.loads(pr["reply_markup"]).get("force_reply") is True
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "777"})
assert bot.OWNER_ID not in bot.pending_add and editor.is_editor(777)

# added editor gets edit button + menu, but NO owner-management buttons
n = len(calls)
bot.handle_text({"chat": {"id": 777}, "from": {"id": 777, "first_name": "PremiumUser"}, "text": "Hi"})
kb3 = json.loads([c for c in calls[n:] if c[0] == "sendMessage"][-1][1]["reply_markup"])
assert any(b.get("callback_data") == "edit:menu" for row in kb3["inline_keyboard"] for b in row)
assert not any(b.get("callback_data") == "owner" for row in kb3["inline_keyboard"] for b in row)
bot.handle_text({"chat": {"id": 777}, "from": {"id": 777}, "text": "/edit"})
menu777 = json.dumps([c for c in calls if c[0] == "sendMessage"][-1][1]["reply_markup"])
assert "edit:welcome" in menu777 and "owner:add" not in menu777

bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "/editors"})
assert "777" in [c for c in calls if c[0] == "sendMessage"][-1][1]["text"]

# editor ko /edit command apne chat scope me milta hai
n = len(calls)
bot.apply_command_scopes()
scoped = [json.loads(p["scope"])["chat_id"] for m, p in calls[n:] if m == "setMyCommands" and p.get("scope")]
assert bot.OWNER_ID in scoped and 777 in scoped
editor_cmd = [p for m, p in calls[n:] if m == "setMyCommands"
              and p.get("scope") and json.loads(p["scope"])["chat_id"] == 777]
assert any(c["command"] == "edit" for c in json.loads(editor_cmd[0]["commands"]))
assert not any(c["command"] == "users" for c in json.loads(editor_cmd[0]["commands"]))

bot.handle_callback({"id": "cbdel", "data": "owner:del",
                     "message": {"chat": {"id": bot.OWNER_ID}, "message_id": 91}})
assert bot.OWNER_ID in bot.pending_del
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "777"})
assert bot.OWNER_ID not in bot.pending_del and not editor.is_editor(777)
bot.handle_text({"chat": {"id": 777}, "from": {"id": 777}, "text": "/edit"})
assert "Samajh nahi aaya" in [c for c in calls if c[0] == "sendMessage"][-1][1]["text"]

os.unlink(tmp.name)
os.unlink(tmp2.name)
print("TEXT EDITOR TESTS PASSED (API calls:", len(calls), ")")
