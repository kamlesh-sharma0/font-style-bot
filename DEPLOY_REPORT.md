# Font Style Bot — Build + Deploy Report

**Date:** 19 Dec 2026
**Status:** ✅ Built, deployed and live-verified

---

## Result

| Item | Value |
|---|---|
| Bot | `@SRCWALA1_FONT_bot` (FONT CHANGER), id `9188281334` |
| GitHub repo | https://github.com/kamlesh-sharma0/font-style-bot |
| Render service | `srv-dcit3knlot8c73c6848g` (name: `font-style-bot`) |
| Live URL | https://font-style-bot.onrender.com → HTTP 200 |
| Deploy | `dep-dcit3l7lot8c73c6867g` → **live** |
| Dashboard | https://dashboard.render.com/web/srv-dcit3knlot8c73c6848g |
| Plan / region | free / singapore, 1 instance |
| Runtime | native python, `python3 bot.py` |
| Env var | `TELEGRAM_BOT_TOKEN` (set on Render, never in code) |
| Auto deploy | on commit to `main` |

## Kya banaya

- Pure Python stdlib Telegram bot (koi pip dependency nahi).
- User text bhejta hai → bot 20 Unicode fonts me convert karke deta hai:
  Bold Serif, Italic Serif, Bold Italic, Elegant Script, Bold Script, Fraktur,
  Bold Fraktur, Double-struck, Sans Bold/Italic/Bold-Italic, Monospace,
  Small Caps, Upside Down, Fullwidth, Circled, Squared, Superscript, Subscript, Wobble.
- Inline keyboard: 5 styles/page, Next/Prev, har style tap karke alag copyable message,
  "📋 All" (20 messages), "🔄 New text", "ℹ️ Help".
- Commands (abhi): `/start`, `/help`, `/styles`, `/edit`, `/editreset`, `/users`.
  (`/about` aur `/cancel` user ki request par hata diye gaye.)
- Render ke liye chhota HTTP health server (`/` → 200) ke saath long polling.

## Verification

- `python3 -m py_compile bot.py fonts.py` → clean.
- `test_fonts.py` → 20/20 styles + specific Unicode codepoint assertions PASS.
- `test_bot_logic.py` → mocked API ke saath 20 calls, command/pagination/style/all PASS.
- Telegram `getMe` → ok, `@SRCWALA1_FONT_bot`.
- `setMyCommands` → ok.
- Local live run → real chat `8607810430` ke `/start`, `/styles`, text message process hue.
- Render live logs → `text from 8607810430: '/help'`, `'/styles'` successfully process hue.

## Issue fix kiya

Deploy ke turant baad Render bot ko `getUpdates 409 Conflict` mil rahe the —
root cause: local background bot ka python process (PID 7963) abhi bhi polling kar raha tha
(shell PID 7961 kill kiya tha, child process nahi). Local process kill karte hi 409 band
ho gaye aur Render bot ne real updates lene shuru kar diye.

## Follow-up fix (19 Dec 2026, later)

**Problem:** User ne bataya ki saare fonts nahi dik rahe the.
**Root cause:** Purana flow "📋 All" par 20 alag messages bhejta tha → Telegram flood
control (HTTP 429, `retry_after`) ki wajah se kuch fonts deliver nahi hote the.
**Fix:**
- Ab koi bhi text bhejte hi **saare 20 fonts ek hi message me** dikte hain
  (`all_styles_text` + `all_keyboard`, 2 buttons/row, preview 160 chars truncate taaki
  4096 limit ke andar rahe).
- Har style ka button → uska poora text alag message me (copy ke liye).
- `api()` me HTTP 429 handling: Telegram bheje `retry_after` par wait karke retry.
- `/styles` bhi ab all-view dikhata hai; purane `p:` page buttons backward-compatible.
- Deploy: commit `b819610`, manual Render deploy `dep-dcit7flbedkc73cr1sb0` → **live**.
- Verify: py_compile + 20 font tests + 9 mocked handler calls PASS;
  live demo message chat `8607810430` ko bheja gaya (message_id 39, 705 chars,
  20/20 styles) → `send ok: True`.

## Owner notification + user tracking (final)

User ne bataya: "koi bhi user bot me message kare to mujhe pata chalna chahiye ki kisne aur kaun-kaun bot use karta hai."

**Add kiya gaya:**
- `record_and_notify(msg)` — har user message par owner (`OWNER_ID`, env `OWNER_CHAT_ID`
  = `8607810430`, default bhi yahi) ko notification: name, username, chat ID, message
  text (300 chars tak), total message count. Owner ki apni messages skip (loop/se spam nahi).
- Non-text messages (photo/sticker/etc.) bhi notify hote hain (`[photo]` etc.).
- `seen_users` tracking: chat_id → {name, username, count, last}.
- `/users` command (owner-only) → sab users ki list with counts. Baaki users ko
  "sirf owner" reply. Commands list me bhi add kiya (`setMyCommands` ok).
- Render env vars: `TELEGRAM_BOT_TOKEN` + `OWNER_CHAT_ID` (dono confirm).
- Deploy: commit `c5cb314`, deploy `dep-dcitaqrncjis73a4gbvg` → **live**, health 200.
- Verify: py_compile + font tests + 20 mocked calls PASS; live demo notification aur
  `/users` report owner ko deliver hue (message_id 44).

**Limitation:** tracking in-memory hai → Render restart/redeploy par list clear ho jati hai
(notifications Telegram me rehti hain). Persistent chahiye to DB add karna hoga.

## Owner-only text editor + Premium emoji (latest)

User ne mangaa: "text editor ka option dal, sirf mere ko wo option aaye, Premium emoji use kar saku."

**Add kiya gaya:**
- `text_editor.py` — editable slots (`welcome`, `help`, `no_text`, `unknown`),
  default texts, JSON store (`bot_texts.json`), entity→HTML converter.
- Owner-only gating: ✏️ button sirf owner keyboard me; `/edit`, `/editreset` aur
  `edit:*` callbacks non-owner ke liye block. Forged callback se bhi guard.
- Flow: `/edit` → slot menu → force-reply prompt → Premium emoji wala text →
  `<tg-emoji emoji-id="…">fallback</tg-emoji>` me save → HTML preview. `↩️ Default`
  aur `/editreset <slot>` se reset.
- UTF-16 → Python offset conversion (astral emoji handle), bold/italic/underline/
  strike/code/pre/spoiler/text_link preserve, overlap skip (valid HTML).
- Placeholders `{name}`, `{chat_id}`.
- `setMyCommands` me `/edit`, `/editreset` add.
- Deploy: commit `ae10e6d`, deploy `dep-dciteqbtqb8s739ncgl0` → **live**, health 200.
- Verify: `test_text_editor.py` PASS (UTF-16 offsets, escaping, owner gating,
  save/reset), pehle ke 20 font tests + 20 handler tests bhi PASS.
  Live demo: edit menu owner ko gaya (message_id 51), `<tg-emoji>` HTML Telegram API ne
  accept kiya (message_id 52), owner button present / non-owner absent confirm.

**Zaroori:** Custom emoji tab dikhegi jab owner ke paas Telegram Premium ho aur bot
direct chat me message bheje. Demo me dummy emoji id tha → fallback 😀 dikhega;
asli emoji ke liye owner khud `/edit` se bheje.

**Limitation:** edits `bot_texts.json` me hain — Render free par ephemeral, redeploy
par reset. Persistent chahiye to DB add karna hoga.

## Final cleanup + Owner option (last change)

User ne `/about`, `/cancel`, phir `/help` hataane ko kaha; aur "owner ka option dal,
usme mera ID dal de" — confirm kiya gaya to **👤 Owner button + `/owner`** banaya.

- Hataaye gaye: `/about`, `/cancel`, `/help` command; `about`/`help` edit slots;
  "ℹ️ Help" button. `setMyCommands` ab sirf: `/start`, `/styles`, `/owner`, `/edit`,
  `/editreset`, `/users`.
- Naya: `owner` editable slot with `{owner_id}` placeholder → default message me
  `🆔 Telegram ID: 8607810430` aur `<a href="tg://user?id=8607810430">Message owner</a>`.
- Sab users ke keyboard me **👤 Owner** button + `/owner` command (sabko dikhte hain).
  Ye text bhi `/edit` se Premium emoji ke saath badla ja sakta hai.
- Welcome default: `Commands: /start /styles /owner`, unknown reply: `/start ya /styles`.
- Deploy: commit `695629b…`, deploy `dep-dcitjl61egvs73e0m52g` → **live**, health 200.
- Verify: py_compile + font tests + 22 handler calls + 14 editor calls PASS.
  Live `/owner` demo owner ko gaya (message_id 66) — ID aur contact link dono the.

## Owner-only visibility + delegation (final)

User ne kaha: "owner, user, edit aur naya option sirf owner ko dikhe, kisi ko nahi;
edit ki cheez bhi dusro ko na dikhe." Aur owner message me `@KAMLESHMODZZ` likhne ko kaha.

- Owner default text ab `📛 @KAMLESHMODZZ` + `🆔 8607810430` dikhata hai (tg link hata diya).
- **👤 Owner button** aur `/owner` ab sirf owner (`8607810430`) ko dikhte hain — pehle
  sabko dik rahe the, ye fix kiya gaya.
- Public keyboard/commands sirf `/start`, `/styles`. Owner ko command scope
  (`botCommandScopeChat`, chat_id 8607810430) se alav command dikhte hain:
  `/owner`, `/edit`, `/editreset`, `/users`, `/editors`, `/addeditor`, `/deleditor`.
- Naya **add-editor** option bhi owner-only menu me hai (`➕ Add editor`, `➖ Remove editor`,
  `👥 Editors list`). Owner chahe to `/addeditor <id/@user>` se kisi ko edit access de
  sakta hai — us chosen user ko sirf ✏️ Edit button dikhega, Owner/Users/Add-editor nahi.
- Edited texts ka preview sirf editor ke chat me jata hai; dusre users ko nahi.
- Deploy: commit `07dca6a`, deploy `dep-dcitnl29lscs7391hi9g` → **live**, health 200.
- Verify: py_compile + font tests + 23 handler calls + 26 editor calls PASS;
  live owner demo (message_id 92) me `@KAMLESHMODZZ` + ID the; owner keyboard me
  `owner`/`edit:menu`, non-owner keyboard me koi bhi nahi.

**Telegram rule (important):** custom emoji bot sirf tab bhej sakta hai jab **bot owner
ke paas Premium** ho ya Fragment se extra username kharida ho. Dusre editor ka Premium
is condition ko poori nahi karta — unhe sirf text edit karne ki ijazat milti hai,
custom emoji render ke liye owner ka Premium zaroori hai. Ye user ko clearly bataya gaya.

## Easy editor button flow (latest)

User ne poocha: "kisi our ko test edit kaise bna sakta hu." Button flow banaya gaya:
- `/edit` → **➕ Add editor** → force-reply prompt → owner ID/@username bhejta hai
  → `add_editor_flow()` user ko add karta hai aur usse khud message jata hai.
- **➖ Remove editor** → force-reply → ID → remove. **👥 Editors list** → list.
- Pending flows `pending_add` / `pending_del` sets me handle hote hain (edit se pehle).
- Deploy: commit `fc38b7d`, deploy `dep-dcitq0mc6qcc739l0lsg` → **live**, health 200.
- Verify: py_compile + font + 23 handler + 30 editor calls PASS; live owner menu bheji
  gayi (message_id 111).

## Owner-only leak fix + 24/7 keep-alive (latest)

User ne bataya ki owner wale options dusro ko bhi dik rahe the (aur wo use nahi kar pa rahe the).
**Root cause:** default welcome text me "Owner tools: /edit /users /editors" line thi —
har user ko /start par dikti thi.Commands scope sahi the, lekin text khud hint de raha tha.

**Fix:**
- Welcome default ab sirf `Commands: /start  /styles` (koi owner hint nahi).
- Non-owner kisi bhi owner command (`/owner`, `/edit`, `/users`, `/editors`,
  `/addeditor`, `/deleditor`, `/editreset`) par ab aam "Samajh nahi aaya" reply milta
  hai — "sirf owner" bata kar option ka existence nahi bataya jata (`deny()` helper).
- Deploy: commit `137d4ba`, deploy `dep-dcitse6q1p3s73ek2ke0` → **live**, health 200.
- Verify: py_compile + font + 23 handler + 30 editor calls PASS; live welcome demo
  (message_id 130) me koi /edit /users /editors /owner nahi tha.

**24/7:** Render free plan inactivity par spin-down karta hai. Iske liye automation
banayi gayi: `aut_28bed0ae70013E364cHBkWBqk3` — har 5 minute me
`https://font-style-bot.onrender.com/` ko ping karti hai (status active).

## DB persistence + /editreset removal (latest)

User ne `/editreset` hataane ko kaha aur poocha "db nhi bnaya hai kya" (user/editor
count persist nahi ho rahe the — pehle ephemeral JSON file thi, har redeploy par clear).

- `db.py` — Neon Postgres SQL-over-HTTP (stdlib urllib, no driver). Env
  `NEON_DATABASE_URL` Render me set kiya (TELEGRAM_BOT_TOKEN + OWNER_CHAT_ID ke saath).
- Tables: `bot_users` (chat_id, name, username, msg_count, last_seen),
  `bot_editors` (chat_id, name, added_at), `bot_texts` (slot, html). Startup par
  `db.init()` + users DB se load; har message par `db.save_user()`.
- `text_editor.py` ab texts aur editors DB me bhi likhta/padhta hai (local JSON fallback).
- `/users` report me ab `📊 Total users` aur `✏️ Total editors` dikte hain.
- `/editreset` command, `↩️ Default` button aur `editreset:` callback — sab hata diye
  gaye. setMyCommands se bhi hata diya.
- Deploy: commit `24335533`, deploy `dep-dciu0vuk1f9s739dvb0g` → **live**, health 200.
  Logs: `DB loaded: 0 users, 0 editors` — Neon se connect hua.
- Verify: py_compile + font + 23 handler + 30 editor calls PASS; Neon par real
  write/read/cleanup test PASS (user, editor, text sab save hue). TEST `/users` report
  owner ko gaya (message_id 161) — user/editor counts dikhaye, phir data cleanup.
- Purana editor ephemeral file me tha aur redeploy par clear ho gaya tha — ab DB hai,
  dobara add karne par hamesha save rahega.

## Reply-to-edit + editor command scope (latest)

User ne kaha: "jis editor ko bna raha hu usko /edit command aana chahiye; bot ne message
kiya usme kami lage to direct reply karu kiya aana chaiye likh kar — wo wahi par edit ho jaye."

- `tracked_msgs` — bot ki har bheji message ka message_id track (slot ke saath).
- `handle_reply_edit(msg)` — owner/editor jab kisi bot message ko reply kare to
  `editMessageText` se **usi message** me naya text (entities→HTML, Premium emoji support).
  Slot wali message ho to naya text `editor.set_text()` se DB/local me bhi save.
  Non-owner reply ignore.
- Slot tracking: welcome, owner, no_text, unknown aur edit preview.
- `set_cmds` / `apply_command_scopes` — public, owner-scope aur **editor-scope** (`/edit`)
  commands. Naye editor ko add karte hi scope set; remove par public scope; startup par
  DB se sab editors ke scopes dobara apply.
- Deploy: commit `043db47`, deploy `dep-dciu6ruk1f9s739ela1g` → **live**, health 200.
  Logs: `DB loaded: 1 users, 1 editors`, `command scopes applied: owner + 1 editors`.
- Verify: py_compile + font + 23 handler + 38 editor calls PASS (reply-edit, non-owner
  ignore, editor scope me /edit hai /users nahi). Feature demo owner ko gaya (message_id 190).
- DB ab real data rakhta hai: user NODU (9132055154) 3 messages, aur wahi editor list me.

## Broadcast + private reply (latest)

User ne do aur features maange: (1) broadcast jo sab users ko jayega, (2) user ki
message ko reply karke message sirf usi user ko.

- `incoming_msgs` — user ki har message ka message_id → chat_id track.
- `handle_reply_to_user()` — owner/editor kisi user message ko reply kare to text
  (entities→HTML, Premium emoji support) sirf usi user ko DM; confirmation sender ko.
  Non-owner blocked.
- `handle_reply_edit()` se farq: bot ki message ko reply = wahi edit; user ki message
  ko reply = us user ko DM. Dono alag tracked maps (`tracked_msgs` / `incoming_msgs`).
- `/broadcast` (owner-only): force-reply prompt ya direct `/broadcast text`. Sab users
  (DB `bot_users` + editors) ko bhejta hai, 0.05s delay + 429 retry, ant me
  `📢 Broadcast done — ✅ N sent, ❌ M failed` report.
- `set_cmds` OWNER_CMDS me `/broadcast` add.
- Deploy: commit `3aaf97c`, deploy `dep-dciumhjtqb8s73an0r9g` → **live**, health 200.
  Logs: `DB loaded: 3 users, 1 editors`, `command scopes applied: owner + 1 editors`.
- Verify: py_compile + font + 33 handler + 38 editor calls PASS (private reply sirf target
  user ko, non-owner block, broadcast 2 users ko gaya + report, non-owner /broadcast block).
  Feature guide owner ko bheja gaya (message_id 239).

## Broadcast/reply "showed sent but didn't arrive" — ROOT CAUSE + FIX

User ne bataya ki broadcast aur reply dono me "bhej diya" dikhta tha par user ko message nahi milta tha.

**Root cause (logs se pakda):**
- Force-reply prompts **bot messages** hote hain. Purane order me reply-handlers
  (`handle_reply_edit`) command/pending-flows se **pehle** chalte the. Isliye
  `/broadcast` ke baad force-reply me likha text us prompt ko edit kar deta tha,
  broadcast nahi chalta tha. Logs: `reply-edit message 248`, `editMessageText HTTP 400`.
- Private reply ke liye user aksar **notification message** ko reply karta hai — us message
  ka user chat se mapping nahi banaya tha, isliye DM nahi hota tha.

**Fix:**
- `handle_text` me order badla: **pending flows → commands → reply handlers → plain text**.
- `notification_msgs` map: owner ko gayi har notification ka message_id → asli user chat.
  `handle_reply_to_user` ab notification map + incoming map dono dekhta hai (notification
  priority). Rule: bot message ko reply = wahi edit; user/notification message ko reply = us user ko DM.
- `send_message` ab force-reply prompts ko `tracked_msgs` me track nahi karta (defensive).
- Deploy: commits `8521d29` + `dciut2u...`, deploys `dep-dcius9ugekts7386k450` then
  `dep-dciut2uk1f9s739h0an0` → **live**, health 200.
- Verify: py_compile + font + 38 handler + 38 editor calls PASS (notification reply DM,
  force-reply broadcast input intercept nahi hota).
- **Real live test:** 3 DB users (8946117202, 5707956654, 9132055154) ko labeled
  "LIVE TEST broadcast" message bheja gaya — API ne 3/3 `ok: True` return kiya,
  message_id 255/256/257, owner report 258. Ab user se confirmation lena baaki hai.

## Fast-reply fix — webhook mode (20 Dec 2026)

**Problem:** User ne bataya "laste reply kar raha hai". Render logs se root cause:
free-tier service 12:09 se 14:14 tak **sleep** raha tha (5-min keep-alive ke bawajood),
aur jab bhi wake hota tha boot me ~8s API/DB calls + container boot = slow reply.

**Fix:**
- `bot.py` me **webhook mode** add kiya (`WEBHOOK_MODE=1`, default on). Telegram ab
  `https://font-style-bot.onrender.com/webhook` par updates bhejta hai — user ka message
  khud sleeping service ko wake karta hai, keep-alive automation par dependence khatam.
  Webhook setup fail ho to purana polling mode automatically fallback.
- `POST /webhook` turant `200` return karta hai; asli processing background thread me
  (Telegram retry/backoff se extra delay nahi).
- **Fast startup:** health server (`GET /`) ab sabse pehle start hota hai; Neon DB +
  command scopes background thread me — pehla update turant process hota hai.
- Keep-alive automation: 5 min → **1 min**, `--max-time 60`, 3 retries
  (`aut_293d304320011SRv8sscIAA9nF`). Ye ab safety layer hai, primary nahi.

**Deploy:** GitHub commit `83f0f54` (`main`), Render deploy `dep-dcju8456e07s73e897hg` → **live**.

**Verify:** py_compile + 20 font + 38 handler + 38 editor + naya `test_webhook.py` PASS.
Live logs: `Webhook live: https://font-style-bot.onrender.com/webhook`,
`Waiting for updates (webhook mode, fast replies)...`. Health `HTTP 200 in 0.99s`.
Live `POST /webhook` test update → `200`, log me `text from 999999999: '/start'` (processed).

## Note

- Token sirf Render environment variable me hai; code ya git me nahi gaya.
- √ Bot ab 24/7 Render par chal raha hai — local session band karne se koi farq nahi padega.
- Future code changes: repo me push karo → Render auto-deploy (ya API se manual deploy).
