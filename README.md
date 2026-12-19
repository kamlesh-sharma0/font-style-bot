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
| `/help` | Kaise use karein |
| `/styles` | Style catalogue dikhata hai |
| `/about` | Bot ke baare me |
| `/users` | **Owner only** — kaun-kaun bot use kar raha hai (name, username, ID, message count) |
| `/cancel` | Store kiya hua text clear karta hai |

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
