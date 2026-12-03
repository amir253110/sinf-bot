import asyncio, hmac, hashlib, json, os, sqlite3, logging
from datetime import datetime, timedelta
from urllib.parse import parse_qsl
from zoneinfo import ZoneInfo
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import (Message, CallbackQuery, InlineKeyboardMarkup,
    InlineKeyboardButton, WebAppInfo, MenuButtonWebApp)

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ["BOT_TOKEN"]
BASE_URL = os.environ.get("BASE_URL", "").rstrip("/")
ADMINS = {int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()}
DB = os.environ.get("DB_PATH", "data.db")
TZ = ZoneInfo("Asia/Tashkent")
DAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]
bot = Bot(TOKEN)
dp = Dispatcher()

# ---------- baza ----------
def q(sql, args=(), fetch=True):
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    cur = c.execute(sql, args); rows = cur.fetchall() if fetch else None
    c.commit(); c.close(); return rows

def init_db():
    q("""CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY, day INT, num INT,
         start TEXT, subject TEXT, room TEXT)""", fetch=False)
    q("""CREATE TABLE IF NOT EXISTS homework(id INTEGER PRIMARY KEY, subject TEXT,
         text TEXT, created TEXT)""", fetch=False)
    q("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY)", fetch=False)

def now(): return datetime.now(TZ)
def lessons(day): return q("SELECT * FROM lessons WHERE day=? ORDER BY num", (day,))

def fmt_day(day, title):
    ls = lessons(day)
    if not ls: return f"📅 {title} ({DAYS[day]}): dars yo'q 🎉"
    t = "\n".join(f"{l['num']}. {l['start']} — {l['subject']} ({l['room']})" for l in ls)
    return f"📅 {title} ({DAYS[day]})\n\n{t}"

def fmt_bag(day):
    subs = list(dict.fromkeys(l["subject"] for l in lessons(day)))
    return "🎒 Sumkaga soling:\n" + "\n".join(f"• {s}" for s in subs) if subs else ""

def fmt_hw(subject):
    rows = q("SELECT * FROM homework WHERE subject=? ORDER BY id DESC LIMIT 3", (subject,))
    if not rows: return f"📚 {subject}: uy vazifasi yo'q"
    return f"📚 {subject}\n\n" + "\n\n".join(f"{r['text']}\n🕒 {r['created']}" for r in rows)

def subjects():
    return [r[0] for r in q("""SELECT subject FROM lessons UNION SELECT subject FROM homework
                               ORDER BY subject""")]

def kb_app():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text="📱 Mini ilovani ochish", web_app=WebAppInfo(url=BASE_URL))]])

async def broadcast(text):
    ok = 0
    for r in q("SELECT id FROM users"):
        try: await bot.send_message(r["id"], text); ok += 1
        except Exception: pass
        await asyncio.sleep(0.05)
    return ok

# ---------- foydalanuvchi buyruqlari ----------
@dp.message(CommandStart())
async def start(m: Message):
    q("INSERT OR IGNORE INTO users VALUES(?)", (m.from_user.id,), fetch=False)
    await m.answer("Salom! 👋 Men sinf yordamchisiman.\n\n/bugun — bugungi jadval\n"
                   "/ertaga — ertangi jadval + sumka\n/vazifa — uy vazifasi\n/help — yordam\n\n"
                   "Har kuni soat 7:00 da jadval yuboraman.", reply_markup=kb_app())

@dp.message(Command("bugun"))
async def today(m: Message): await m.answer(fmt_day(now().weekday(), "Bugun"))

@dp.message(Command("ertaga"))
async def tomorrow(m: Message):
    d = (now() + timedelta(days=1)).weekday()
    await m.answer(fmt_day(d, "Ertaga") + "\n\n" + fmt_bag(d))

@dp.message(Command("vazifa"))
async def hw(m: Message):
    subs = subjects()
    if not subs: return await m.answer("Hozircha fanlar yo'q.")
    rows = [[InlineKeyboardButton(text=s, callback_data=f"hw:{s}"[:64])] for s in subs]
    await m.answer("Fanni tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

@dp.callback_query(lambda c: c.data.startswith("hw:"))
async def hw_pick(c: CallbackQuery):
    await c.message.answer(fmt_hw(c.data[3:])); await c.answer()

@dp.message(Command("help"))
async def help_(m: Message):
    t = "/start /bugun /ertaga /vazifa /help"
    if m.from_user.id in ADMINS:
        t += ("\n\n👑 Admin:\n/dars kun(1-7)|raqam|vaqt|fan|xona\n/dars_ochir id\n/jadval — id lar ro'yxati\n"
              "/vazifa_qosh fan|matn\n/elon matn — hammaga yuboradi")
    await m.answer(t)

# ---------- admin buyruqlari ----------
def admin(m): return m.from_user.id in ADMINS
def arg(m): return (m.text.split(maxsplit=1) + [""])[1].strip()

@dp.message(Command("dars"))
async def add_lesson(m: Message):
    if not admin(m): return
    try:
        d, n, t, s, r = [x.strip() for x in arg(m).split("|")]
        q("INSERT INTO lessons(day,num,start,subject,room) VALUES(?,?,?,?,?)",
          (int(d) - 1, int(n), t, s, r), fetch=False); await m.answer("✅ Qo'shildi")
    except Exception:
        await m.answer("Format: /dars 1|1|08:30|Matematika|12-xona")

@dp.message(Command("dars_ochir"))
async def del_lesson(m: Message):
    if admin(m): q("DELETE FROM lessons WHERE id=?", (arg(m),), fetch=False); await m.answer("🗑 O'chirildi")

@dp.message(Command("jadval"))
async def all_lessons(m: Message):
    if not admin(m): return
    rows = q("SELECT * FROM lessons ORDER BY day,num")
    await m.answer("\n".join(f"#{r['id']} {DAYS[r['day']][:3]} {r['num']}. {r['start']} {r['subject']} {r['room']}"
                             for r in rows) or "Bo'sh")

@dp.message(Command("vazifa_qosh"))
async def add_hw(m: Message):
    if not admin(m): return
    try:
        s, t = [x.strip() for x in arg(m).split("|", 1)]
        q("INSERT INTO homework(subject,text,created) VALUES(?,?,?)",
          (s, t, now().strftime("%d.%m %H:%M")), fetch=False)
        await m.answer("✅ Vazifa qo'shildi")
    except Exception:
        await m.answer("Format: /vazifa_qosh Matematika|25-bet 3,4-masalalar")

@dp.message(Command("elon"))
async def announce(m: Message):
    if admin(m) and arg(m): await m.answer(f"✅ {await broadcast('📢 E’lon\n\n' + arg(m))} kishiga yuborildi")

# ---------- ertalabki eslatma 07:00 ----------
async def reminder():
    while True:
        n = now(); nxt = n.replace(hour=7, minute=0, second=0, microsecond=0)
        if nxt <= n: nxt += timedelta(days=1)
        await asyncio.sleep((nxt - n).total_seconds())
        d = now().weekday()
        if lessons(d): await broadcast("☀️ Xayrli tong!\n\n" + fmt_day(d, "Bugun"))

# ---------- mini app API ----------
def auth(request):
    try:
        data = dict(parse_qsl(request.headers.get("X-Init-Data", ""), strict_parsing=True))
        h = data.pop("hash")
        s = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
        key = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(hmac.new(key, s.encode(), hashlib.sha256).hexdigest(), h): raise ValueError
        return json.loads(data["user"])["id"]
    except Exception:
        raise web.HTTPUnauthorized()

async def api_data(request):
    uid = auth(request); n = now()
    sch = {}
    for k, off in (("today", 0), ("tomorrow", 1)):
        d = (n + timedelta(days=off)).weekday()
        sch[k] = {"day": DAYS[d], "lessons": [dict(l) for l in lessons(d)],
                  "bag": list(dict.fromkeys(l["subject"] for l in lessons(d)))}
    hw = [dict(r) for r in q("SELECT * FROM homework ORDER BY id DESC LIMIT 50")]
    return web.json_response({"admin": uid in ADMINS, "schedule": sch, "homework": hw, "subjects": subjects()})

async def api_post(request):
    if auth(request) not in ADMINS: raise web.HTTPForbidden()
    b = await request.json()
    if request.path.endswith("homework"):
        q("INSERT INTO homework(subject,text,created) VALUES(?,?,?)",
          (b["subject"][:60], b["text"][:1500], now().strftime("%d.%m %H:%M")), fetch=False)
    else:
        asyncio.create_task(broadcast("📢 E’lon\n\n" + b["text"][:3000]))
    return web.json_response({"ok": True})

async def index(_): return web.FileResponse(os.path.join(os.path.dirname(__file__), "webapp", "index.html"))

async def main():
    init_db()
    app = web.Application()
    app.add_routes([web.get("/", index), web.get("/health", lambda r: web.Response(text="ok")),
                    web.get("/api/data", api_data), web.post("/api/homework", api_post),
                    web.post("/api/announce", api_post)])
    runner = web.AppRunner(app); await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 8080))).start()
    if BASE_URL:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Jadval", web_app=WebAppInfo(url=BASE_URL)))
    asyncio.create_task(reminder())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
