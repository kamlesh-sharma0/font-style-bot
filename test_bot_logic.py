#!/usr/bin/env python3
"""Token-free tests for bot.py handlers (API mocked)."""
import json
import bot

calls = []
bot.api = lambda m, p=None, retries=3: (calls.append((m, p)), {"ok": True})[1]

# /start
bot.handle_text({"chat": {"id": 1}, "text": "/start"})
assert calls[-1][0] == "sendMessage" and "Font Style Bot" in calls[-1][1]["text"]

# plain text
bot.handle_text({"chat": {"id": 1}, "text": "Hello"})
assert bot.user_texts[1] == "Hello"
msgs = [c for c in calls if c[0] == "sendMessage"]
kb = json.loads(msgs[-1][1]["reply_markup"])
assert len(kb["inline_keyboard"]) == 7
assert kb["inline_keyboard"][0][0]["callback_data"] == "s:0"

# tap a style -> standalone message
n = len(calls)
bot.handle_callback({"id": "cb1", "data": "s:3",
                     "message": {"chat": {"id": 1}, "message_id": 10}})
out = [c for c in calls[n:] if c[0] == "sendMessage"][0][1]["text"]
assert out == bot.fonts.STYLES[3][1]("Hello")

# next page -> editMessageText
n = len(calls)
bot.handle_callback({"id": "cb2", "data": "p:1",
                     "message": {"chat": {"id": 1}, "message_id": 10}})
edits = [c for c in calls[n:] if c[0] == "editMessageText"]
assert edits and "6." in edits[0][1]["text"]

# all -> 20 messages
n = len(calls)
bot.handle_callback({"id": "cb3", "data": "all",
                     "message": {"chat": {"id": 1}, "message_id": 10}})
assert sum(1 for c in calls[n:] if c[0] == "sendMessage") == 20

# cancel clears state
bot.handle_text({"chat": {"id": 1}, "text": "/cancel"})
assert 1 not in bot.user_texts

print("BOT LOGIC TESTS PASSED (total API calls:", len(calls), ")")
