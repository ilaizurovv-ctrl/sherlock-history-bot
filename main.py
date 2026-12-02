import asyncio
import hashlib
import html
import os

from aiohttp import web
from datetime import datetime, timezone

import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, ChatMemberUpdated, Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = os.getenv("DB_PATH", "sherlock.sqlite3")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
dp = Dispatcher()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe(value):
    return html.escape(str(value or ""))


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS profiles (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            phone TEXT
        );
        CREATE TABLE IF NOT EXISTS profile_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            first_name TEXT,
            last_name TEXT,
            observed_at TEXT NOT NULL,
            chat_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS memberships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            chat_id INTEGER NOT NULL,
            chat_title TEXT,
            event TEXT NOT NULL,
            observed_at TEXT NOT NULL
        );
        """)
        cur = await db.execute("PRAGMA table_info(profiles)")
        columns = {row[1] for row in await cur.fetchall()}
        if "phone" not in columns:
            await db.execute("ALTER TABLE profiles ADD COLUMN phone TEXT")
        await db.commit()


async def observe(user, chat_id=None):
    stamp = now()
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT username, first_name, last_name FROM profiles WHERE user_id=?", (user.id,))
        old = await cur.fetchone()
        current = (user.username, user.first_name, user.last_name)
        if old is None:
            await db.execute(
                "INSERT INTO profiles(user_id,username,first_name,last_name,first_seen,last_seen) VALUES(?,?,?,?,?,?)",
                (user.id, *current, stamp, stamp),
            )
            changed = True
        else:
            changed = old != current
            await db.execute(
                "UPDATE profiles SET username=?,first_name=?,last_name=?,last_seen=? WHERE user_id=?",
                (*current, stamp, user.id),
            )
        if changed:
            await db.execute(
                "INSERT INTO profile_history(user_id,username,first_name,last_name,observed_at,chat_id) VALUES(?,?,?,?,?,?)",
                (user.id, *current, stamp, chat_id),
            )
        await db.commit()


@dp.message(CommandStart())
async def start(message: Message):
    await observe(message.from_user, message.chat.id)
    await message.answer(
        "🔎 Sherlock History Bot\n\n"
        "Я показываю только сведения, которые сам наблюдал в чатах, где установлен.\n"
        "Я не могу узнать дату создания аккаунта, все группы человека или историю до установки бота.\n\n"
        "Команды:\n/me — мои наблюдения\n/user ID или @username — поиск среди известных боту (только администратор)\n"
        "/sharephone — добровольно отправить свой номер боту\n/privacy — что сохраняется"
    )


@dp.message(Command("privacy"))
async def privacy(message: Message):
    await message.answer(
        "Сохраняются Telegram ID, username, имя и фамилия, время первого наблюдения, "
        "изменения профиля, события вступления/выхода в чатах, где установлен бот, и номер телефона только если владелец сам отправил свой контакт. "
        "Бот не может получить номер по username или ID. Данные относятся только к наблюдениям бота."
    )


async def render_profile(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM profiles WHERE user_id=?", (user_id,))
        p = await cur.fetchone()
        if not p:
            return None
        cur = await db.execute(
            "SELECT username,first_name,last_name,observed_at FROM profile_history WHERE user_id=? ORDER BY id DESC LIMIT 10",
            (user_id,),
        )
        history = await cur.fetchall()
        cur = await db.execute(
            "SELECT chat_id,chat_title,event,observed_at FROM memberships WHERE user_id=? ORDER BY id DESC LIMIT 20",
            (user_id,),
        )
        memberships = await cur.fetchall()

    username = "@" + safe(p["username"]) if p["username"] else "не указан"
    display_name = (safe(p["first_name"]) + " " + safe(p["last_name"])).strip() or "не указано"
    lines = [
        "🔎 <b>Наблюдаемый профиль</b>",
        f"ID: <code>{user_id}</code>",
        f"Имя: {display_name}",
        f"Username: {username}",
        f"Телефон: {safe(p['phone']) if p['phone'] else 'не предоставлен владельцем'}",
        f"Первое наблюдение: {safe(p['first_seen'])}",
        f"Последнее наблюдение: {safe(p['last_seen'])}",
        "",
        "<b>История изменений (до 10 записей):</b>",
    ]
    if history:
        lines += [
            f"• {safe(h['observed_at'])}: @{safe(h['username']) if h['username'] else '—'} / "
            f"{safe(h['first_name'])} {safe(h['last_name'])}"
            for h in history
        ]
    else:
        lines.append("Пока нет записей.")
    lines += ["", "<b>События в известных чатах:</b>"]
    if memberships:
        lines += [
            f"• {safe(m['event'])} — {safe(m['chat_title']) or str(m['chat_id'])} ({safe(m['observed_at'])})"
            for m in memberships
        ]
    else:
        lines.append("Пока нет записей о вступлении/выходе.")
    lines += ["", "<i>Это история наблюдений бота, а не полная история аккаунта Telegram.</i>"]
    return "\n".join(lines)


@dp.message(Command("me"))
async def me(message: Message):
    await observe(message.from_user, message.chat.id)
    report = await render_profile(message.from_user.id)
    await message.answer(report, parse_mode="HTML")


@dp.message(Command("user"))
async def user_lookup(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("Эта команда доступна только администраторам бота.")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Использование: /user 123456789 или /user @username")
        return
    query = parts[1].strip().lstrip("@")
    async with aiosqlite.connect(DB_PATH) as db:
        if query.isdigit():
            user_id = int(query)
        else:
            cur = await db.execute(
                "SELECT user_id FROM profiles WHERE lower(username)=lower(?) ORDER BY last_seen DESC LIMIT 1",
                (query,),
            )
            row = await cur.fetchone()
            user_id = row[0] if row else None
    if user_id is None:
        await message.answer("Такого пользователя пока нет среди наблюдений бота. Username сам по себе не даёт доступ к его профилю.")
        return
    report = await render_profile(user_id)
    await message.answer(report or "Пользователь пока не встречался в наблюдениях этого бота.", parse_mode="HTML")


@dp.message(Command("sharephone"))
async def share_phone_prompt(message: Message):
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Поделиться своим номером", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer("Нажми кнопку ниже, если хочешь добровольно отправить боту свой номер телефона.", reply_markup=keyboard)


@dp.message(F.contact)
async def save_shared_contact(message: Message):
    contact = message.contact
    if not message.from_user or contact.user_id != message.from_user.id:
        await message.answer("Сохраняю только собственный номер, отправленный владельцем аккаунта.", reply_markup=ReplyKeyboardRemove())
        return
    await observe(message.from_user, message.chat.id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE profiles SET phone=? WHERE user_id=?", (contact.phone_number, message.from_user.id))
        await db.commit()
    await message.answer("Спасибо! Твой номер сохранён в профиле.", reply_markup=ReplyKeyboardRemove())


@dp.message(F.from_user)
async def track_messages(message: Message):
    if message.from_user and not message.from_user.is_bot:
        await observe(message.from_user, message.chat.id)


@dp.chat_member()
async def track_membership(event: ChatMemberUpdated):
    user = event.new_chat_member.user
    await observe(user, event.chat.id)
    old_status = event.old_chat_member.status
    new_status = event.new_chat_member.status
    member_statuses = {"member", "administrator", "creator", "restricted"}
    was_member = old_status in member_statuses
    is_member = new_status in member_statuses
    if was_member != is_member:
        label = "join" if is_member else "leave"
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT INTO memberships(user_id,chat_id,chat_title,event,observed_at) VALUES(?,?,?,?,?)",
                (user.id, event.chat.id, event.chat.title, label, now()),
            )
            await db.commit()


async def main():
    if not TOKEN:
        raise RuntimeError("Set BOT_TOKEN environment variable. Do not put the token in source code.")
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME")
    if not host:
        raise RuntimeError("RENDER_EXTERNAL_HOSTNAME is missing; deploy this app as a Render Web Service.")

    await init_db()
    bot = Bot(TOKEN)
    webhook_secret = hashlib.sha256(TOKEN.encode()).hexdigest()

    async def health(_request):
        return web.Response(text="Sherlock History Bot is running")

    async def telegram_webhook(request):
        if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != webhook_secret:
            raise web.HTTPUnauthorized()
        payload = await request.json()
        update = Update.model_validate(payload, context={"bot": bot})
        await dp.feed_update(bot, update)
        return web.Response(text="ok")

    await bot.set_webhook(
        url=f"https://{host}/webhook",
        secret_token=webhook_secret,
        allowed_updates=dp.resolve_used_update_types(),
    )

    app = web.Application()
    app.router.add_get("/health", health)
    app.router.add_post("/webhook", telegram_webhook)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "10000")))
    await site.start()
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
