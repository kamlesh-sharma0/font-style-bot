# ✨ Telegram Font Style Bot

Ek **naya** Telegram bot: tum text bhejte ho, bot usse 20 alag Unicode "fonts" me
convert karke deta hai — including **Elegant Serif**, Script, Fraktur, Double-struck,
Bold/Italic, Monospace, Small Caps, Upside Down, Circled, aur bhi bahut kuch.

- **Naya token** chalega (purane panel/bot se koi lena-dena nahi).
- **Zero dependencies** — sirf Python stdlib. Phone (TunTun) aur Render dono pe chalega.
- Text sirf Unicode se badalta hai → kisi bhi app me copy-paste hota hai (image nahi).
- **Fast replies:** deployed bot webhook mode me chalata hai (`/webhook`) — Render free
  tier sleep ke baad bhi user ka message khud service ko wake karta hai. Webhook setup
  fail ho to polling fallback. Local run me polling mode default se chal jata hai
  (`WEBHOOK_MODE=0` karke force bhi kar sakte ho).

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
| `/start` | Welcome + intro (sabko) |
| `/styles` | Style catalogue (sabko) |

**Sirf owner (`8607810430`) ke chat me dikhte hain** (Telegram command scope se):

| Command | Kaam |
|---|---|
| `/owner` | 👤 Owner info (@KAMLESHMODZZ + ID) |
| `/users` | kaun-kaun bot use kar raha hai |
| `/edit` | bot texts edit karo (Premium emoji ke saath) |
| `/editors` | add kiye gaye editors ki list |
| `/addeditor <id/@user>` | naya editor add karo |
| `/deleditor <id/@user>` | editor hatao |
| `/broadcast` | sab users ko broadcast message bhejo |

> Baaki users ko na 👤 Owner button dikhta hai, na Edit/Users/Add-editor — aur na hi
> ye commands unke menu me hote hain. Welcome text me bhi inka zikr nahi hai.
> Agar koi non-owner ye command bheje to usse aam "samajh nahi aaya" reply milta hai
> (ye bata kar nahi ki "sirf owner" hai). Edited text ka preview bhi sirf editor ko jata hai.

## 👤 Owner option (sirf owner ke liye)

**👤 Owner** button aur `/owner` command sirf owner (`8607810430`) ko dikte hain.
Isme owner ka username aur ID hota hai:

```
👤 Owner

📛 @KAMLESHMODZZ
🆔 Telegram ID: 8607810430
```

Ye text bhi `/edit` se (Premium emoji ke saath) badla ja sakta hai — slot: `owner`.

## Owner-only text editor + Telegram Premium emoji ✏️

Sirf owner (`OWNER_CHAT_ID`) ko keyboard me **✏️ Edit text** button dikhta hai —
baaki users ko nahi. Owner chahe to `/addeditor <id/@username>` se kisi aur ko bhi
edit access de sakta hai; us case me sirf us chosen user ko button dikhega.
Owner ke alava kisi ko 👤 Owner / /users / add-editor buttons nahi dikte.

**Flow:**
1. `/edit` ya **✏️ Edit text** button dabao → editable slots ka menu:
   `welcome` (/start), `owner` (/owner), `no_text`, `unknown`.
2. Jis slot ko badalna hai uspe tap karo → bot force-reply prompt bhejega.
3. Naya text bhejo — **Telegram Premium custom emoji ke saath** (bold/italic/link bhi).
4. Bot use HTML me save karke preview bhejega (custom emoji render hogi).
5. `/editreset` hata diya gaya hai — wapas default chahiye to `/edit` se dobara default text bhejo.

## Reply karke wahi message edit karo 💡

Bot ne koi bhi message bheji ho (welcome, preview, owner info, unknown reply...) aur usme
kami lage to **usi message ko reply karke** naya text bhej do — bot `editMessageText` se
**usi jagah** message update kar dega ("wahi par edit ho jaye"). Agar message kisi editable
slot (`welcome`, `owner`, `no_text`, `unknown`) ki thi to naya text DB me bhi save ho jata hai.

- Ye sirf owner aur owner-dwara add kiye editors kar sakte hain; baaki users ka reply ignore hota hai.
- Naya text Premium emoji ke saath bhej sakte ho (wahi HTML conversion).

## Editor ko command menu me `/edit`

Jise bhi `/addeditor` se add kiya jata hai, uske chat me `/edit` command apne command
menu me aa jata hai (chat-scope se). `/users`, `/addeditor`, `/deleditor` etc. sirf owner
ke menu me rehte hain. Bot restart/deploy par ye scopes DB se dobara apply ho jate hain.

**Kaise kaam karta hai:**
- Incoming `entities` me `custom_emoji` type hota hai (`custom_emoji_id`).
- Use `<tg-emoji emoji-id="...">fallback</tg-emoji>` me convert karke `bot_texts.json`
  me store karte hain; bhejte waqt `parse_mode=HTML` → asli custom emoji dikti hai.
- UTF-16 offsets ko Python indices me convert kiya gaya hai (astral emoji 2 units hoti hain).
- Bold/italic/underline/strike/code/pre/spoiler/text_link bhi preserve hote hain;
  overlapping entities skip ki jati hain taaki HTML valid rahe.
- Placeholders available: `{name}`, `{chat_id}`.

**Zaroori condition (important):** Telegram ke rules according custom emoji sirf tab
bheji ja sakti hai jab **bot owner ke paas Telegram Premium** ho (ya bot ke liye
Fragment se extra username kharida gaya ho). Kisi dusre editor ke Premium se ye
kaam **nahi** karega — bot message apne token se bhejta hai, isliye owner ka Premium
zaroori hai. Aapke paas Premium nahi hai to custom emoji jagah fallback emoji dikhegi.
Dusre ko edit access dene se sirf *text* badalne ki ijazat milti hai, emoji render nahi
badalta. Sirf Unicode/fancy text hamesha kaam karega.

**Storage:** `bot_texts.json` (app folder me). Render free tier par filesystem ephemeral
hai → restart/redeploy par edits reset ho jate hain. Persistent chahiye to DB add karna hoga.

## 📢 Broadcast aur sirf-ek-user ko reply

**Broadcast (sabko):** `/broadcast` bhejo → bot poochega "jo message bhejna hai wo likho"
→ likh kar bhejo → message DB ke **sab users** (aur editors) ko jayega. Seedha bhi kar
sakte ho: `/broadcast tumhara message`. Owner hi kar sakta hai. Baad me report milti hai:
`📢 Broadcast done — ✅ N sent, ❌ M failed`. Premium emoji bhi bhej sakte ho (force-reply wale flow me).

**Sirf usi user ko reply:** Koi user bot ko message bheje → us message ko **reply** karke
jo bhi likh kar bhejo → wo message **sirf usi user** ko jayega (baaki ko nahi). Owner aur
add kiye editors ye kar sakte hain. Premium emoji support hai. Confirmation owner/editor
ko milti hai: `✅ Reply bhej diya gaya: <ID>`.

> Farq yaad rakho: **bot ki apni message** ko reply karo → usi message me edit hoti hai
> (upar wala feature). **User ki message** ko reply karo → us user ko DM jata hai.

## Dusre user ko "test edit" access kaise dein

1. Us user se bola: bot ko `/start` ya koi message bhej de. Tumhe notification me uska
   `🆔 ID: 123456789` mil jayega.
2. Tum khud bot me `/edit` bhejo → **➕ Add editor** dabao → bot poochega "ID ya @username
   bhejo" → wo ID bhej do (`123456789` ya `@username`).
3. Bot us user ko khud message karke batayega: "Tumhe edit ki ijazat mil gayi, /edit bhejo."
4. Ab us user ke keyboard me sirf **✏️ Edit text** button aa jayega. Wo slot chun ke text
   bhej sakta hai; preview usi ko jayega, dusro ko nahi.
5. Hataane ke liye: `/edit` → **➖ Remove editor** → ID bhejo. List dekhne ke liye
   **👥 Editors list** ya `/editors`.

Command se bhi karna ho to: `/addeditor 123456789`, `/deleditor 123456789`, `/editors`.
Ye sab sirf tumhe dikte hain.

> ⚠️ Dusra editor sirf **text** badal sakta hai. Premium wali custom emoji ke liye
> bot owner ka Premium zaroori hai — dusre ke Premium se emoji render nahi hogi.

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
