#!/usr/bin/env python3
"""Token-free tests for bot.py handlers (API mocked)."""
import json
import bot

calls = []
_counter = [0]


def fake_api(m, p=None, retries=3):
    calls.append((m, p))
    _counter[0] += 1
    return {"ok": True, "result": {"message_id": 1000 + _counter[0]}}


bot.api = fake_api
bot.seen_users.clear()
bot.tracked_msgs.clear()
bot.incoming_msgs.clear()
bot.pending_broadcast.clear()
bot.notification_msgs.clear()

# /start
bot.handle_text({"chat": {"id": 1}, "text": "/start"})
assert calls[-1][0] == "sendMessage" and "Font Style Bot" in calls[-1][1]["text"]

# plain text -> ALL 20 styles in ONE message
bot.handle_text({"chat": {"id": 1}, "text": "Hello"})
assert bot.user_texts[1] == "Hello"
msgs = [c for c in calls if c[0] == "sendMessage"]
last = msgs[-1][1]
kb = json.loads(last["reply_markup"])
for i in range(20):
    assert f"{i + 1}. {bot.fonts.STYLES[i][0]}" in last["text"], f"style {i} missing"
assert len(kb["inline_keyboard"]) == 11  # 10 rows x 2 styles + nav row
assert kb["inline_keyboard"][0][0]["callback_data"] == "s:0"
assert kb["inline_keyboard"][0][1]["callback_data"] == "s:1"

# tap a style -> standalone message with full text
n = len(calls)
bot.handle_callback({"id": "cb1", "data": "s:3",
                     "message": {"chat": {"id": 1}, "message_id": 10}})
out = [c for c in calls[n:] if c[0] == "sendMessage"][0][1]["text"]
assert out == bot.fonts.STYLES[3][1]("Hello")

# legacy page callback still works
n = len(calls)
bot.handle_callback({"id": "cb2", "data": "p:1",
                     "message": {"chat": {"id": 1}, "message_id": 10}})
edits = [c for c in calls[n:] if c[0] == "editMessageText"]
assert edits and "6." in edits[0][1]["text"]

# "all" now edits into a single consolidated message (no 20-message flood)
n = len(calls)
bot.handle_callback({"id": "cb3", "data": "all",
                     "message": {"chat": {"id": 1}, "message_id": 10}})
new_msgs = [c for c in calls[n:] if c[0] == "sendMessage"]
new_edits = [c for c in calls[n:] if c[0] == "editMessageText"]
assert len(new_msgs) == 0 and len(new_edits) == 1
assert all(f"{i + 1}. " in new_edits[0][1]["text"] for i in range(20))

# long text stays under Telegram's 4096-char limit
long_text = "H" * 2000
long_msg = bot.all_styles_text(long_text)
assert len(long_msg) < 4096, len(long_msg)

# /owner command aur 👤 Owner button SIRF owner ko dikhte hain
n = len(calls)
bot.handle_text({"chat": {"id": 55}, "from": {"id": 55}, "text": "/owner"})
assert "Samajh nahi aaya" in [c for c in calls[n:] if c[0] == "sendMessage" and c[1]["chat_id"] == 55][0][1]["text"]
bot.handle_text({"chat": {"id": 55}, "from": {"id": 55}, "text": "hello"})
kb2 = json.loads([c for c in calls if c[0] == "sendMessage"][-1][1]["reply_markup"])
assert not any(b.get("callback_data") in ("owner", "edit:menu")
               for row in kb2["inline_keyboard"] for b in row)
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "/owner"})
own = [c for c in calls if c[0] == "sendMessage" and c[1]["chat_id"] == bot.OWNER_ID][-1][1]
assert "@KAMLESHMODZZ" in own["text"] and "8607810430" in own["text"]

# owner notification: any user's message reaches owner with identity + content
bot.seen_users.clear()
n = len(calls)
bot.handle_text({
    "chat": {"id": 55, "first_name": "Ravi"},
    "from": {"id": 55, "first_name": "Ravi", "last_name": "Kumar", "username": "ravi_k"},
    "text": "Hello bot",
})
notifs = [c for c in calls[n:] if c[0] == "sendMessage"
          and c[1]["chat_id"] == bot.OWNER_ID and c[1]["text"].startswith("🔔")]
assert notifs, "owner notification missing"
ntxt = notifs[0][1]["text"]
assert "Ravi Kumar" in ntxt and "@ravi_k" in ntxt and "55" in ntxt and "Hello bot" in ntxt
assert 55 in bot.seen_users and bot.seen_users[55]["count"] == 1

# second message increments count, no duplicate user entry
bot.handle_text({
    "chat": {"id": 55, "first_name": "Ravi"},
    "from": {"id": 55, "first_name": "Ravi", "username": "ravi_k"},
    "text": "Again",
})
assert bot.seen_users[55]["count"] == 2 and len(bot.seen_users) == 1

# owner's own message does NOT notify owner
n = len(calls)
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID, "first_name": "Owner"}, "text": "/start"})
assert not [c for c in calls[n:] if c[0] == "sendMessage"
            and c[1]["chat_id"] == bot.OWNER_ID and c[1]["text"].startswith("🔔")]

# /users is owner-only and lists tracked users
n = len(calls)
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "text": "/users"})
rep = [c for c in calls[n:] if c[0] == "sendMessage"][0][1]["text"]
assert "Ravi" in rep and "55" in rep and "messages: 2" in rep
n = len(calls)
bot.handle_text({"chat": {"id": 77}, "text": "/users"})
assert "Samajh nahi aaya" in [c for c in calls[n:] if c[0] == "sendMessage"
                         and c[1]["chat_id"] == 77][0][1]["text"]

# private reply: user ki message ko reply karke sirf usi user ko jayega
bot.incoming_msgs[5555] = 55
n = len(calls)
bot.handle_text({
    "chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID, "first_name": "Owner"},
    "text": "sirf tumhe bheja", "reply_to_message": {"message_id": 5555},
})
dms = [c for c in calls[n:] if c[0] == "sendMessage" and c[1]["chat_id"] == 55]
assert dms and "sirf tumhe bheja" in dms[0][1]["text"]
assert not [c for c in calls[n:] if c[0] == "editMessageText"]

# non-owner private reply blocked
n = len(calls)
bot.handle_text({
    "chat": {"id": 77}, "from": {"id": 77},
    "text": "hack", "reply_to_message": {"message_id": 5555},
})
assert not [c for c in calls[n:] if c[0] == "sendMessage" and c[1]["chat_id"] == 55
            and "hack" in c[1]["text"]]

# notification message pe reply = asli user ko DM (sabse common case)
bot.notification_msgs[7777] = 44
n = len(calls)
bot.handle_text({
    "chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID, "first_name": "Owner"},
    "text": "notification pe reply", "reply_to_message": {"message_id": 7777},
})
dms = [c for c in calls[n:] if c[0] == "sendMessage" and c[1]["chat_id"] == 44]
assert dms and "notification pe reply" in dms[0][1]["text"]
assert not [c for c in calls[n:] if c[0] == "editMessageText"]

# force-reply broadcast input (reply_to_message ke saath) ab intercept nahi hota
bot.seen_users.clear()
bot.seen_users[11] = {"name": "U1", "username": "", "count": 1, "last": ""}
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "/broadcast"})
assert bot.OWNER_ID in bot.pending_broadcast
n = len(calls)
bot.handle_text({
    "chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID},
    "text": "broadcast via force reply", "reply_to_message": {"message_id": 7777},
})
assert not [c for c in calls[n:] if c[0] == "editMessageText"]
assert any(c[0] == "sendMessage" and c[1]["chat_id"] == 11
           and "broadcast via force reply" in c[1]["text"] for c in calls[n:])

# broadcast: sab users ko message (force-reply flow)
bot.seen_users.clear()
bot.seen_users[11] = {"name": "U1", "username": "", "count": 1, "last": ""}
bot.seen_users[22] = {"name": "U2", "username": "", "count": 2, "last": ""}
n = len(calls)
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "/broadcast"})
assert bot.OWNER_ID in bot.pending_broadcast
bot.handle_text({"chat": {"id": bot.OWNER_ID}, "from": {"id": bot.OWNER_ID}, "text": "sabko message"})
sent = [c for c in calls[n:] if c[0] == "sendMessage" and c[1]["chat_id"] in (11, 22)]
assert len(sent) == 2 and all("sabko message" in c[1]["text"] for c in sent)
assert any(c[0] == "sendMessage" and c[1]["chat_id"] == bot.OWNER_ID
           and "Broadcast done" in c[1]["text"] for c in calls[n:])

# non-owner broadcast blocked
bot.handle_text({"chat": {"id": 55}, "from": {"id": 55}, "text": "/broadcast sabko"})
assert "Samajh nahi aaya" in [c for c in calls if c[0] == "sendMessage" and c[1]["chat_id"] == 55][-1][1]["text"]

# state cleanup (direct, /cancel hata diya gaya hai)
bot.user_texts.pop(1, None)
bot.pending_edit.pop(1, None)
assert 1 not in bot.user_texts

print("BOT LOGIC TESTS PASSED (total API calls:", len(calls), ")")
