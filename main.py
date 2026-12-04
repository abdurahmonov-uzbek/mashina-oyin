import os, hmac, hashlib, asyncio
from urllib.parse import quote
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

TOKEN = os.environ["BOT_TOKEN"]
GAME = os.environ["GAME_SHORT_NAME"]
GAME_URL = os.environ["GAME_URL"]
BASE = os.environ["BASE_URL"].rstrip("/")
PORT = int(os.environ.get("PORT", 10000))

bot = Bot(TOKEN)
dp = Dispatcher()

def sign(data):
    return hmac.new(TOKEN.encode(), data.encode(), hashlib.sha256).hexdigest()[:16]

@dp.message(Command("start", "play"))
async def start(m: Message):
    await m.answer_game(GAME)

@dp.callback_query(F.game_short_name)
async def play(cb: CallbackQuery):
    if cb.inline_message_id:
        ref = f"i:{cb.inline_message_id}"
    else:
        ref = f"c:{cb.message.chat.id}:{cb.message.message_id}"
    data = f"{cb.from_user.id}|{ref}"
    url = f"{GAME_URL}?api={quote(BASE)}&d={quote(data)}&s={sign(data)}"
    await cb.answer(url=url)

async def score(request):
    h = {"Access-Control-Allow-Origin": "*"}
    try:
        j = await request.json()
        data, sig, s = j["d"], j["s"], int(j["score"])
    except Exception:
        return web.Response(status=400, headers=h)
    if not hmac.compare_digest(sig, sign(data)) or not 0 <= s <= 10000:
        return web.Response(status=403, headers=h)
    uid, ref = data.split("|", 1)
    kind, rest = ref.split(":", 1)
    try:
        if kind == "i":
            await bot.set_game_score(user_id=int(uid), score=s, inline_message_id=rest)
        else:
            chat, mid = rest.split(":")
            await bot.set_game_score(user_id=int(uid), score=s, chat_id=int(chat), message_id=int(mid))
    except Exception as e:
        print("score error:", e)
    return web.Response(text="ok", headers=h)

async def main():
    app = web.Application()
    app.router.add_get("/", lambda r: web.Response(text="ok"))
    app.router.add_post("/score", score)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    await dp.start_polling(bot)

asyncio.run(main())
