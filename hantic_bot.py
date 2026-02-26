import os
import json
import aiofiles
import asyncio
import aiohttp
from datetime import datetime, timezone
from typing import Optional

from aiogram import Bot, Dispatcher, types, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, WebAppInfo
)
from aiohttp import web

from util.util import normalize_phone
from util.n8n import send_to_n8n

# ==================== НАСТРОЙКИ ====================

# Загрузка токена
try:
    with open('txt/token.txt', 'r', encoding='utf-8') as f:
        TOKEN = f.read().strip()
except FileNotFoundError:
    print("❌ Файл txt/token.txt не найден!")
    exit()

# Инициализация бота
bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

# Хранилище состояний
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Кэш
file_cache = {}
json_cache = {}

# Состояния FSM
class UserState(StatesGroup):
    waiting_for_number_entry = State()
    waiting_for_number_entry2 = State()
    awaiting_question_text = State()

print("✅ Бот стартовал! Проверка логов работает.")

# ==================== УТИЛИТЫ ====================

async def load_file_cached(file_path: str) -> str:
    if file_path in file_cache:
        return file_cache[file_path]
    try:
        async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
            content = await f.read()
            file_cache[file_path] = content
            return content
    except FileNotFoundError:
        return ""

async def load_json_cached(file_path: str) -> dict:
    if file_path in json_cache:
        return json_cache[file_path]
    try:
        async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
            content = await f.read()
            data = json.loads(content)
            json_cache[file_path] = data
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

async def preload_files():
    files_to_cache = [
        'txt/by_clicking.txt', 'txt/greetings1.txt', 'txt/share_number.txt',
        'txt/number_is_finding.txt', 'txt/number_is_not_finding.txt',
        'txt/not_registration_in_the_park.txt', 'txt/not_registration_in_the_park_2.txt',
        'txt/invite_friend.txt', 'txt/ask.txt', 'txt/about_us.txt', 'txt/bot_features.txt'
    ]
    for file in files_to_cache:
        await load_file_cached(file)
    await load_json_cached('json/db.json')
    await load_json_cached('json/ya.json')
    print("✅ Все файлы загружены в кэш")

# ==================== БЕЗОПАСНАЯ ОТПРАВКА ====================

async def safe_send_message(chat_id: int, text: str, **kwargs):
    try:
        await bot.send_message(chat_id, text, **kwargs)
    except Exception as e:
        print(f"❌ Ошибка отправки сообщения в чат {chat_id}: {e}")

async def safe_edit_text(message: types.Message, text: str, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except Exception as e:
        print(f"❌ Ошибка редактирования сообщения {message.message_id}: {e}")

# ==================== ОБРАБОТЧИКИ ====================

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    caption_text = await load_file_cached('txt/by_clicking.txt') or " "
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text='Принять', callback_data='start_button')]
    ])
    await safe_send_message(message.chat.id, caption_text, reply_markup=markup, disable_web_page_preview=True)

@dp.callback_query(F.data == 'start_button')
async def handle_start_button(callback: types.CallbackQuery):
    await callback.answer()
    await handle_accept(callback)

@dp.callback_query(F.data == 'accept_button')
async def handle_accept(callback: types.CallbackQuery):
    await callback.answer()
    caption = await load_file_cached('txt/greetings1.txt') or "Здравствуйте! Поделитесь номером телефона."
    share_inline = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text='Поделиться номером', callback_data='share_number')]
    ])
    if os.path.exists('video.mp4'):
        try:
            with open('video.mp4', 'rb') as vid:
                await callback.message.answer_video(
                    video=types.BufferedInputFile(vid.read(), filename='video.mp4'),
                    caption=caption,
                    reply_markup=share_inline
                )
        except Exception as e:
            print(f"❌ Ошибка отправки видео: {e}")
    else:
        await safe_send_message(callback.message.chat.id, caption, reply_markup=share_inline)

@dp.callback_query(F.data == 'share_number')
async def handle_share_number(callback: types.CallbackQuery):
    await callback.answer()
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception as e:
        print(f"⚠️ Не удалось убрать инлайн-кнопку: {e}")
    
    caption = await load_file_cached('txt/share_number.txt') or "Здравствуйте! Поделитесь номером телефона."
    markup = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📞 Поделиться номером", request_contact=True)]],
        resize_keyboard=True, one_time_keyboard=True
    )
    await safe_send_message(callback.message.chat.id, caption, reply_markup=markup)

@dp.message(F.contact)
async def handle_contact(message: types.Message, state: FSMContext):
    if not message.contact:
        await safe_send_message(message.chat.id, "❌ Не удалось получить контакт.")
        return

    phone = normalize_phone(message.contact.phone_number)
    print(f"📞 Сырой номер: {message.contact.phone_number}")
    print(f"📞 Нормализованный: {phone}")

    await safe_send_message(message.chat.id, "⏳ Проверяем ваш номер в базе...", reply_markup=ReplyKeyboardRemove())

    db_data = await load_json_cached('json/db.json')
    users = db_data.get('users', [])
    found = any(normalize_phone(user.get('phone_number', '')) == phone for user in users)

    if found:
        msg = await load_file_cached('txt/number_is_finding.txt') or "✅ Ваш номер найден!"
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Главное меню", callback_data='main_menu')]
        ])
        await safe_send_message(message.chat.id, msg, reply_markup=markup)
    else:
        msg = await load_file_cached('txt/number_is_not_finding.txt') or "❌ Номер не найден."
        await state.set_state(UserState.waiting_for_number_entry)
        await safe_send_message(message.chat.id, msg)

@dp.message(UserState.waiting_for_number_entry)
async def handle_user_question(message: types.Message, state: FSMContext):
    user_phone = message.text.strip()
    phone = normalize_phone(user_phone)
    print("Телефон, который ввел пользователь", phone)
    
    await state.clear()
    
    ya_data = await load_json_cached('json/ya.json')
    users = ya_data.get('users', [])
    found = any(normalize_phone(user.get('phone_number', '')) == phone for user in users)
    
    if found:
        msg = await load_file_cached('txt/number_is_finding.txt') or "✅ Ваш номер найден в базе данных! Добро пожаловать."
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Главное меню", callback_data='main_menu')]
        ])
        await safe_send_message(message.chat.id, msg, reply_markup=markup)
    else:
        msg = await load_file_cached('txt/not_registration_in_the_park.txt') or "❌ Ваш номер не найден в базе. Обратитесь в поддержку."
        await state.set_state(UserState.waiting_for_number_entry2)
        await safe_send_message(message.chat.id, msg)

@dp.message(UserState.waiting_for_number_entry2)
async def handle_user_question2(message: types.Message, state: FSMContext):
    user_phone = message.text.strip()
    await state.clear()
    
    ya_data = await load_json_cached('json/ya.json')
    users = ya_data.get('users', [])
    found = any(normalize_phone(user.get('phone_number', '')) == user_phone for user in users)
    
    if found:
        msg = await load_file_cached('txt/number_is_finding.txt') or "✅ Ваш номер найден в базе данных! Добро пожаловать."
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Главное меню", callback_data='main_menu')]
        ])
        await safe_send_message(message.chat.id, msg, reply_markup=markup)
    else:
        msg = await load_file_cached('txt/not_registration_in_the_park_2.txt') or "❌ Ваш номер не найден в базе. Обратитесь в поддержку."
        await safe_send_message(message.chat.id, msg)
    
    await send_main_menu(message.chat.id)

async def send_main_menu(chat_id: int):
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Войти в профиль", web_app=WebAppInfo(url=MINI_APP_URL)),
         InlineKeyboardButton(text="📤 Пригласи друга", callback_data='invite')],
        [InlineKeyboardButton(text="❓ Задать вопрос", callback_data='question'),
         InlineKeyboardButton(text="⋯ Еще", callback_data='more')]
    ])
    await safe_send_message(chat_id, "📋 Главное меню. Выберите действие:", reply_markup=markup)

async def show_main_menu(callback: types.CallbackQuery):
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Войти в профиль", callback_data='profile'),
         InlineKeyboardButton(text="📤 Пригласи друга", callback_data='invite')],
        [InlineKeyboardButton(text="❓ Задать вопрос", callback_data='question'),
         InlineKeyboardButton(text="⋯ Еще", callback_data='more')]
    ])
    await safe_edit_text(callback.message, "📋 Главное меню. Выберите действие:", markup)
    await callback.answer()

@dp.callback_query(F.data == 'main_menu')
async def handle_main_menu(callback: types.CallbackQuery):
    await show_main_menu(callback)

@dp.callback_query(F.data == 'back_to_main')
async def handle_back_to_main(callback: types.CallbackQuery):
    await show_main_menu(callback)

@dp.callback_query(F.data == 'profile')
async def handle_profile(callback: types.CallbackQuery):
    await callback.answer()
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Открыть профиль", web_app=WebAppInfo(url=MINI_APP_URL))],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data='main_menu')]
    ])
    text = "🔐 <b>Личный кабинет Hantico</b>\n\nОткройте профиль в Mini App — быстро и удобно, прямо в Telegram."
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception as e:
        print(f"Ошибка при редактировании: {e}")
        await callback.message.answer(text, reply_markup=markup)

@dp.callback_query(F.data == 'invite')
async def handle_invite(callback: types.CallbackQuery):
    text = await load_file_cached('txt/invite_friend.txt') or "Пригласите друга и получите бонус! Поделитесь ссылкой: https://t.me/your_bot"
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Зарегистрироваться", callback_data='register')],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data='back_to_main')]
    ])
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception as e:
        print(f"Ошибка при редактировании сообщения: {e}")
    await callback.answer()

@dp.callback_query(F.data == 'question')
async def handle_question(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()
    text = await load_file_cached('txt/ask.txt') or "Задайте вопрос"
    await state.set_state(UserState.awaiting_question_text)
    await callback.message.answer(text)

@dp.message(UserState.awaiting_question_text, F.text)
async def handle_question_text(message: types.Message, state: FSMContext):
    question_text = message.text.strip()
    await state.update_data(question=question_text)
    await state.clear()
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Отправить", callback_data='send_question')],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data='back_to_main')]
    ])
    await message.answer(
        f"🔔 Ваш вопрос:\n\n<i>{question_text}</i>\n\nНажмите 'Отправить', чтобы отправить в поддержку.",
        reply_markup=markup
    )

@dp.callback_query(F.data == 'send_question')
async def handle_send_question(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    question = data.get('question')
    if not question:
        await safe_send_message(callback.message.chat.id, "❌ Не удалось получить ваш вопрос.")
        await show_main_menu(callback)
        return
    
    await safe_edit_text(callback.message, "✅ Ваш вопрос отправлен! Спасибо, мы ответим в ближайшее время.")
    await show_main_menu(callback)
    await callback.answer()

    n8n_data = {
        "type": "question",
        "chat_id": callback.message.chat.id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "question": question
    }
    # Отправляем в фоне
    asyncio.create_task(send_to_n8n(n8n_data))
    print(f"📨 Вопрос отправлен в n8n: {question}")

@dp.callback_query(F.data == 'more')
async def handle_more(callback: types.CallbackQuery):
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📌 О нас", callback_data='about_us')],
        [InlineKeyboardButton(text="⚙️ Возможности бота", callback_data='bot_features')],
        [InlineKeyboardButton(text="⬅️ Назад", callback_data='back_to_main')]
    ])
    try:
        await callback.message.edit_text("📌 Дополнительная информация:", reply_markup=markup)
    except Exception as e:
        print(f"Ошибка при открытии меню 'Еще': {e}")
    await callback.answer()

@dp.callback_query(F.data == 'about_us')
async def handle_about_us(callback: types.CallbackQuery):
    text = await load_file_cached('txt/about_us.txt') or "📘 О нас:\n\nМы команда..."
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data='more')]])
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception as e:
        print(f"Ошибка при открытии 'О нас': {e}")
    await callback.answer()

@dp.callback_query(F.data == 'bot_features')
async def handle_bot_features(callback: types.CallbackQuery):
    text = await load_file_cached('txt/bot_features.txt') or "🔧 Возможности бота:\n\n• Проверка номера..."
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data='more')]])
    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except Exception as e:
        print(f"Ошибка при открытии 'Возможности бота': {e}")
    await callback.answer()

# ==================== ВЕБХУК ====================

async def handle_webhook(request: web.Request):
    print("🔄 Начало обработки вебхука...")
    try:
        data = await request.json()
        print(f"📥 Получен update_id={data.get('update_id')}")
        update = types.Update(**data)
        await dp.feed_update(bot=bot, update=update)
        print("✅ Апдейт обработан")
        return web.Response(text="OK", status=200)
    except Exception as e:
        print(f"🔴 ОШИБКА: {e}")
        return web.Response(text="Error", status=400)

app = web.Application()
app.router.add_post('/webhook', handle_webhook)
app.router.add_get('/health', lambda _: web.Response(text='OK'))

# ==================== ЗАПУСК ====================

async def on_startup():
    print("🤖 Бот запущен...")
    await preload_files()
    webhook_url = "https://dojo666.ru/webhook"
    await bot.set_webhook(webhook_url)
    print(f"✅ Вебхук установлен: {webhook_url}")

async def main():
    print("🚀 Запуск бота...")
    await on_startup()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 5000)
    await site.start()
    print("🌐 Сервер запущен на http://0.0.0.0:5000")
    try:
        await asyncio.Future()
    except KeyboardInterrupt:
        pass
    finally:
        await runner.cleanup()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен вручную")
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
