#!/usr/bin/env python3
"""Webhook HTTP handler test — token/API ki zarurat nahi."""
import json
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer

import bot

calls = []
bot.handle_update = lambda update: calls.append(update)

server = ThreadingHTTPServer(("127.0.0.1", 0), bot.Health)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

# Health check
with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
    assert r.status == 200
    assert r.read() == b"ok"

# Webhook update
update = {"update_id": 1, "message": {"message_id": 2, "text": "hi", "chat": {"id": 3}}}
req = urllib.request.Request(
    f"http://127.0.0.1:{port}/webhook",
    data=json.dumps(update).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=5) as r:
    assert r.status == 200

for _ in range(50):
    if calls:
        break
    time.sleep(0.02)
assert calls == [update], f"update process nahi hua: {calls}"

# Unknown path -> 404
try:
    urllib.request.urlopen(
        urllib.request.Request(f"http://127.0.0.1:{port}/nope", data=b"{}", method="POST"),
        timeout=5,
    )
    raise AssertionError("404 expected")
except urllib.error.HTTPError as e:
    assert e.code == 404

server.shutdown()
print("WEBHOOK TESTS PASSED (health 200, webhook update processed, 404 on unknown path)")
