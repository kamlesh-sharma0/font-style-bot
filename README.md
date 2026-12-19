# ✨ Telegram Font Style Bot

Ek **naya** Telegram bot: tum text bhejte ho, bot usse 20 alag Unicode "fonts" me
convert karke deta hai — including **Elegant Serif**, Script, Fraktur, Double-struck,
Bold/Italic, Monospace, Small Caps, Upside Down, Circled, aur bhi bahut kuch.

- **Naya token** chalega (purane panel/bot se koi lena-dena nahi).
- **Zero dependencies** — sirf Python stdlib. Phone (TunTun) aur Render dono pe chalega.
- Text sirf Unicode se badalta hai → kisi bhi app me copy-paste hota hai (image nahi).

---

## Files

```
font-style-bot/
├── bot.py            # asli bot (Telegram polling + health server)
├── fonts.py          # 20 Unicode font converters + catalogue
├── test_fonts.py     # local font test (koi token nahi chahiye)
├── test_bot_logic.py # handler test (API mocked, token nahi chahiye)
├── text_editor.py    # owner-only editable texts + Premium emoji -> HTML
├── test_text_editor.py # editor tests (UTF-16 offsets, owner gating, save/reset)
├── requirements.txt  # empty (stdlib only)
├── Dockerfile        # Render / kisi bhi Docker host ke liye
└── README.md
```

---

## Chalane ke liye

### 1. Token daalo
BotFather se naya bot bana kar token lo, phir:

```bash
export TELEGRAM_BOT_TOKEN="123456789:AA......."
python3 bot.py
```

Ya `.env` style me ( agar shell support kare ):
```bash
TELEGRAM_BOT_TOKEN="..." python3 bot.py
```

### 2. Local test (token ke bina)
```bash
python3 test_fonts.py
python3 test_bot_logic.py
python3 -m py_compile bot.py fonts.py
```

### 3. Render par deploy (Web Service)
- **Build Command:** `pip install -r requirements.txt`  (empty file, fast)
- **Start Command:** `python3 bot.py`
- **Environment Variables:** `TELEGRAM_BOT_TOKEN` = tumhara token
- Bot khud hi `PORT` (default 8000) par ek health server chalata hai taaki Render
  service "live" dikhe. Asli kaam long-polling se hota hai.

### Dockerfile (optional)
```bash
docker build -t fontbot .
docker run -e TELEGRAM_BOT_TOKEN="..." -p 8000:8000 fontbot
```

---

## Bot commands

| Command | Kaam |
|---|---|
| `/start` | Welcome + intro |
| `/styles` | Style catalogue dikhata hai |
| `/owner` | **Sabko dikhta hai** — 👤 Owner button bhi, jisme owner ID aur contact link |
| `/users` | **Owner only** — kaun-kaun bot use kar raha hai (name, username, ID, message count) |
| `/edit` | **Owner only** — bot texts edit karo (Telegram Premium emoji ke saath) |
| `/editreset <slot>` | **Owner only** — us slot ko default par wapas karo |

## 👤 Owner option

Har user ke keyboard me **👤 Owner** button aur `/owner` command hota hai. Ye message
sabko dikta hai aur isme owner ka Telegram ID (`8607810430`) aur contact link hota hai:

```
👤 Owner

🆔 Telegram ID: 8607810430
📩 Contact: Message owner
```

Koi bhi user ispe tap karke owner se direct contact kar sakta hai. Ye text bhi `/edit`
se (Premium emoji ke saath) badla ja sakta hai — slot: `owner`.

## Owner-only text editor + Telegram Premium emoji ✏️

Sirf owner (`OWNER_CHAT_ID`) ko keyboard me **✏️ Edit text (Premium emoji)** button
dikhta hai — baaki users ko nahi. `/edit` bhi sirf owner kaam karega.

**Flow:**
1. `/edit` ya **✏️ Edit text** button dabao → editable slots ka menu:
   `welcome` (/start), `owner` (/owner), `no_text`, `unknown`.
2. Jis slot ko badalna hai uspe tap karo → bot force-reply prompt bhejega.
3. Naya text bhejo — **Telegram Premium custom emoji ke saath** (bold/italic/link bhi).
4. Bot use HTML me save karke preview bhejega (custom emoji render hogi).
5. `↩️ Default` ya `/editreset <slot>` se wapas default.

**Kaise kaam karta hai:**
- Incoming `entities` me `custom_emoji` type hota hai (`custom_emoji_id`).
- Use `<tg-emoji emoji-id="...">fallback</tg-emoji>` me convert karke `bot_texts.json`
  me store karte hain; bhejte waqt `parse_mode=HTML` → asli custom emoji dikti hai.
- UTF-16 offsets ko Python indices me convert kiya gaya hai (astral emoji 2 units hoti hain).
- Bold/italic/underline/strike/code/pre/spoiler/text_link bhi preserve hote hain;
  overlapping entities skip ki jati hain taaki HTML valid rahe.
- Placeholders available: `{name}`, `{chat_id}`.

**Zaroori condition:** Telegram custom emoji tab dikhti hai jab **bot owner ke paas
Telegram Premium** ho aur bot direct private/group chat me message bheje. Jin clients
me support nahi hai wahan fallback emoji dikhega.

**Storage:** `bot_texts.json` (app folder me). Render free tier par filesystem ephemeral
hai → restart/redeploy par edits reset ho jate hain. Persistent chahiye to DB add karna hoga.

## Owner notification (new)

Jab bhi koi user bot ko message karega, owner (`OWNER_CHAT_ID`, default `8607810430`)
ko turant ek notification jayegi:

```
🔔 Bot message
👤 Ravi Kumar (@ravi_k)
🆔 ID: 123456789
💬 Jo bhi message bheja
📊 Total messages: 3
```

- Owner ki apni messages par notification nahi jati (loop/se spam se bachne ke liye).
- `/users` owner ko sab users ka list deta hai (name, username, ID, kitne messages, last seen).
- Tracking in-memory hai → Render restart par list clear ho jati hai (notifications Telegram me
  hamesha rehti hain). Persistent chahiye to DB add kar sakte hain.
- Photo/sticker jaise non-text messages bhi notify hote hain (`[photo]` etc.).

## Use flow
1. Bot ko koi bhi text bhejo.
2. Bot **saare 20 fonts ek hi message me** dikhata hai (koi font chhupa nahi).
3. Har style ka button hota hai → tap karo → uska **poora text** alag message me
   milta hai (long-press → Copy kar sakte ho).
4. **🔄 New text** se naya text bhejne ko keh deta hai.
5. Purane page buttons (Next/Prev) bhi kaam karte hain, par default view ab "sab ek saath" hai.

> **Note:** Pehle "📋 All" 20 alag messages bhejta tha — Telegram flood control
> (HTTP 429 `retry_after`) ki wajah se kuch fonts user tak nahi pahunchte the.
> Ab sab kuch ek message me hai + API helper 429 ko `retry_after` ke saath handle karta hai.

## Styles (20)
Bold Serif, Italic Serif, Bold Italic, Elegant Script, Bold Script, Fraktur,
Bold Fraktur, Double-struck, Sans Bold, Sans Italic, Sans Bold Italic, Monospace,
Small Caps, Upside Down, Fullwidth, Circled, Squared, Superscript, Subscript, Wobble.

## Note
- Kuch rare letters (jaise `q`, `x` small-caps me) reserved Unicode na hone ki wajah se
  waisa hi reh jate hain — ye expected hai.
- Custom emoji / images convert nahi hote; sirf regular text.
- Token kabhi code me mat likho — hamesha env var me rakho.
