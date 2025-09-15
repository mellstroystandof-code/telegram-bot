import json
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

# 🔑 Данные бота
TOKEN = "8324488288:AAEz2TL9kqCI90nI1MWOs5zH54aQXbMoiV4"
ADMIN_ID = 7289964251

# 📦 База сообщений (память)
messages_db = {}
blocked_users = set()
reply_mode = {}  # хранит кому админ отвечает

bot = Bot(token=TOKEN)
dp = Dispatcher()

# 📂 Сохранение базы в файл
def save_db():
    with open("messages.json", "w", encoding="utf-8") as f:
        json.dump({"messages": messages_db, "blocked": list(blocked_users)}, f, ensure_ascii=False, indent=2)

# 📂 Загрузка базы из файла
def load_db():
    global messages_db, blocked_users
    try:
        with open("messages.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            messages_db = data.get("messages", {})
            blocked_users = set(data.get("blocked", []))
    except FileNotFoundError:
        pass

# 🏠 Главное меню админа
def admin_menu():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📬 Входящие", callback_data="inbox")],
        [InlineKeyboardButton(text="🚫 Заблокированные", callback_data="blocked")],
        [InlineKeyboardButton(text="💾 Сохранить", callback_data="save"),
         InlineKeyboardButton(text="📂 Загрузить", callback_data="load")]
    ])
    return kb

# 🚀 Старт и меню
@dp.message(F.text.in_({"/start", "/menu"}))
async def start_cmd(message: Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer("📌 Админ-меню:", reply_markup=admin_menu())
    else:
        await message.answer("📩 Напиши сообщение админу, и оно будет доставлено!")

# 📥 Прием сообщений от пользователей
@dp.message()
async def forward_to_admin(message: Message):
    # если админ в режиме ответа
    if message.from_user.id == ADMIN_ID and message.from_user.id in reply_mode:
        target_id = reply_mode.pop(message.from_user.id)
        try:
            await bot.send_message(target_id, f"✉ Ответ админа:\n\n{message.text}")
            await message.answer("✅ Сообщение отправлено пользователю!", reply_markup=admin_menu())
        except:
            await message.answer("❌ Не удалось отправить сообщение.", reply_markup=admin_menu())
        return

    # если обычный юзер пишет
    user_id = str(message.from_user.id)
    if message.from_user.id in blocked_users:
        await message.answer("🚫 Вы заблокированы админом.")
        return

    if user_id not in messages_db:
        messages_db[user_id] = []
    messages_db[user_id].append({
        "text": message.text,
        "time": message.date.isoformat(),
        "name": message.from_user.full_name,
        "username": message.from_user.username
    })

    await message.answer("✅ Сообщение отправлено, ждите ответа!")
    await bot.send_message(ADMIN_ID, f"📨 Новое сообщение от {message.from_user.full_name}")

# 📬 Входящие
@dp.callback_query(F.data == "inbox")
async def show_inbox(callback: CallbackQuery):
    active_users = {uid: msgs for uid, msgs in messages_db.items() if msgs}
    if not active_users:
        await callback.message.edit_text("📭 Нет входящих сообщений.", reply_markup=admin_menu())
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[])
    for user_id, msgs in active_users.items():
        last = msgs[-1]
        user_name = last.get("name", "Без имени")
        kb.inline_keyboard.append([
            InlineKeyboardButton(
                text=f"{user_name} ({len(msgs)} сообщений)",
                callback_data=f"open_{user_id}"
            )
        ])
    await callback.message.edit_text("📬 Входящие:", reply_markup=kb)

# 📂 Открыть диалог
@dp.callback_query(F.data.startswith("open_"))
async def open_dialog(callback: CallbackQuery):
    user_id = callback.data.split("_")[1]
    msgs = messages_db.get(user_id, [])
    if not msgs:
        await callback.message.edit_text("❌ Сообщений нет.", reply_markup=admin_menu())
        return

    text = f"💬 Диалог с {msgs[-1].get('name', 'Без имени')} ({user_id}):\n\n"
    for m in msgs[-10:]:
        uname = f"@{m['username']}" if m.get("username") else "—"
        text += f"🕒 {m['time']}\n"
        text += f"ник: {uname}\n"
        text += f"айди: {user_id}\n"
        text += f"сообщение: {m['text']}\n\n"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Профиль", callback_data=f"profile_{user_id}")],
        [InlineKeyboardButton(text="✍ Ответить", callback_data=f"reply_{user_id}")],
        [InlineKeyboardButton(text="🗑 Удалить прочитанное", callback_data=f"clear_{user_id}")],
        [InlineKeyboardButton(text="🚫 Заблокировать", callback_data=f"block_{user_id}")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="inbox")]
    ])
    await callback.message.edit_text(text, reply_markup=kb)

# ✍ Ответить
@dp.callback_query(F.data.startswith("reply_"))
async def reply_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    reply_mode[callback.from_user.id] = user_id
    await callback.message.edit_text(f"✍ Напиши сообщение для пользователя {user_id}")

# 👤 Профиль
@dp.callback_query(F.data.startswith("profile_"))
async def show_profile(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    try:
        chat = await bot.get_chat(user_id)
        text = f"👤 Профиль:\n\n"
        text += f"Имя: {chat.full_name}\n"
        text += f"ID: {chat.id}\n"
        if chat.username:
            text += f"Username: @{chat.username}\n"
            text += f"Ссылка: https://t.me/{chat.username}\n"
        if chat.bio:
            text += f"Bio: {chat.bio}\n"
    except:
        text = f"❌ Не удалось получить профиль {user_id}"

    await callback.message.edit_text(text, reply_markup=admin_menu())

# 🗑 Удалить прочитанное
@dp.callback_query(F.data.startswith("clear_"))
async def clear_messages(callback: CallbackQuery):
    user_id = callback.data.split("_")[1]
    if user_id in messages_db:
        messages_db[user_id] = []
    await callback.message.edit_text(f"🗑 Сообщения от {user_id} удалены.", reply_markup=admin_menu())

# 🚫 Блокировка
@dp.callback_query(F.data.startswith("block_"))
async def block_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    blocked_users.add(user_id)
    await callback.message.edit_text(f"🚫 Пользователь {user_id} заблокирован.", reply_markup=admin_menu())

# 🔓 Разблокировка
@dp.callback_query(F.data.startswith("unblock_"))
async def unblock_user(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    if user_id in blocked_users:
        blocked_users.remove(user_id)
    await callback.message.edit_text(f"🔓 Пользователь {user_id} разблокирован.", reply_markup=admin_menu())

# 📂 Заблокированные
@dp.callback_query(F.data == "blocked")
async def show_blocked(callback: CallbackQuery):
    if not blocked_users:
        await callback.message.edit_text("✅ Нет заблокированных пользователей.", reply_markup=admin_menu())
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🔓 Разблокировать {uid}", callback_data=f"unblock_{uid}")]
        for uid in blocked_users
    ])
    await callback.message.edit_text("🚫 Заблокированные:", reply_markup=kb)

# 💾 Сохранение
@dp.callback_query(F.data == "save")
async def save_cmd(callback: CallbackQuery):
    save_db()
    await callback.message.edit_text("💾 Данные сохранены!", reply_markup=admin_menu())

# 📂 Загрузка
@dp.callback_query(F.data == "load")
async def load_cmd(callback: CallbackQuery):
    load_db()
    await callback.message.edit_text("📂 Данные загружены!", reply_markup=admin_menu())

# 📜 Запуск
async def main():
    load_db()
    print("🤖 Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
