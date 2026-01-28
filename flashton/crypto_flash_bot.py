# купить бота/проект @DmJohnRent
# купить бота/проект @DmJohnRent
# купить бота/проект @DmJohnRent
import asyncio
import aiosqlite
import logging
import os
import shutil
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.client.session.aiohttp import AiohttpSession

# === НАСТРОЙКИ ===
# купить бота/проект @DmJohnRent
BOT_TOKEN = "8056037166:AAGNyXyD0VAFef4MQqq-WHkVuDZyECq1xTI"
ADMIN_ID = 8274845121
DB_FILE = "users.db"
BACKUP_DIR = "backups"

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Адрес TON кошелька для пополнений
TON_WALLET = "UQDBaEseg_6g7L4fHSZDySlXan32QdAIucH5jV004gdehZTL"

# Курс обмена
FLASH_TON_RATE = 1000  # 1000 Flash TON = 1 TON
MIN_PAYMENT = 0.5  # Минимальная оплата в TON

# === ИНИЦИАЛИЗАЦИЯ ===
# купить бота/проект @DmJohnRent
# купить бота/проект @DmJohnRent
# Используем кастомную сессию с таймаутами
session = AiohttpSession(
    timeout=30  # 30 секунд таймаут
)
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()

# === СОЗДАНИЕ БАЗЫ И БЭКАП ДИРЕКТОРИИ ===
# купить бота/проект @DmJohnRent
async def init_db():
    # Создаем директорию для бэкапов
    os.makedirs(BACKUP_DIR, exist_ok=True)
    
    async with aiosqlite.connect(DB_FILE) as db:
        # Удаляем старую таблицу и создаем новую с правильной структурой
        await db.execute("DROP TABLE IF EXISTS users")
        await db.execute("DROP TABLE IF EXISTS deposits")
        
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            balance REAL DEFAULT 0,
            flash_balance REAL DEFAULT 0,
            is_banned INTEGER DEFAULT 0,
            reg_date TEXT,
            last_bonus TEXT
        )
        """)
        await db.execute("""
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount REAL,
            status TEXT DEFAULT 'pending',
            created_at TEXT,
            ton_address TEXT
        )
        """)
        
        # Сбрасываем бан для админа
        await db.execute(
            "INSERT OR REPLACE INTO users (user_id, username, balance, flash_balance, is_banned, reg_date) VALUES (?, ?, ?, ?, ?, ?)",
            (ADMIN_ID, "admin", 0, 0, 0, datetime.now().isoformat())
        )
        
        await db.commit()
        logger.info("✅ База данных пересоздана с правильной структурой")

# === ФУНКЦИИ ДЛЯ БЭКАПА ===
# купить бота/проект @DmJohnRent
async def create_backup():
    """Создает резервную копию базы данных"""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(BACKUP_DIR, f"backup_{timestamp}.db")
        
        # Закрываем все соединения с базой перед копированием
        shutil.copy2(DB_FILE, backup_file)
        
        logger.info(f"✅ Создан бэкап базы данных: {backup_file}")
        return backup_file
    except Exception as e:
        logger.error(f"❌ Ошибка при создании бэкапа: {e}")
        return None

# купить бота/проект @DmJohnRent
async def auto_backup_task():
    """Задача для автоматического создания бэкапов каждый час"""
    while True:
        try:
            await asyncio.sleep(3600)  # Ждем 1 час
            await create_backup()
            
            # Удаляем старые бэкапы (оставляем только последние 24)
            backup_files = sorted([f for f in os.listdir(BACKUP_DIR) if f.startswith("backup_") and f.endswith(".db")])
            if len(backup_files) > 24:
                for old_backup in backup_files[:-24]:
                    os.remove(os.path.join(BACKUP_DIR, old_backup))
                    logger.info(f"🗑 Удален старый бэкап: {old_backup}")
                    
        except Exception as e:
            logger.error(f"❌ Ошибка в задаче авто-бэкапа: {e}")

# купить бота/проект @DmJohnRent
async def get_latest_backup():
    """Получает самый свежий бэкап"""
    try:
        backup_files = [f for f in os.listdir(BACKUP_DIR) if f.startswith("backup_") and f.endswith(".db")]
        if not backup_files:
            return None
        latest_backup = sorted(backup_files)[-1]
        return os.path.join(BACKUP_DIR, latest_backup)
    except Exception as e:
        logger.error(f"❌ Ошибка при получении последнего бэкапа: {e}")
        return None

# === FSM СОСТОЯНИЯ ===
# купить бота/проект @DmJohnRent
class Withdraw(StatesGroup):
    waiting_for_address = State()
    waiting_for_amount = State()

class AdminEditBalance(StatesGroup):
    waiting_for_amount = State()
    target_user = State()

class AdminBlockUser(StatesGroup):
    waiting_for_user_id = State()

class Deposit(StatesGroup):
    waiting_for_amount = State()

class BuyFlashCustom(StatesGroup):
    waiting_for_amount = State()

# === КЛАВИАТУРЫ ===
# купить бота/проект @DmJohnRent
def main_keyboard(is_admin=False):
    kb = [
        [KeyboardButton(text="💰 Профиль"), KeyboardButton(text="💎 Купить Flash TON")],
        [KeyboardButton(text="💸 Пополнить баланс"), KeyboardButton(text="🎁 Получить бонус")],
        [KeyboardButton(text="🏦 Вывести Flash TON")]
    ]
    if is_admin:
        kb.append([KeyboardButton(text="🛠 Админ панель")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

# купить бота/проект @DmJohnRent
def back_keyboard():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="⬅️ Назад")]], resize_keyboard=True)

def admin_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👥 Пользователи"), KeyboardButton(text="💰 Пополнить/Списать баланс")],
            [KeyboardButton(text="🚫 Блокировка/Разблокировка"), KeyboardButton(text="💾 Управление бэкапами")],
            [KeyboardButton(text="⬅️ Назад")]
        ],
        resize_keyboard=True
    )

def backup_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📥 Скачать базу данных"), KeyboardButton(text="🔄 Создать бэкап")],
            [KeyboardButton(text="📊 Статистика бэкапов"), KeyboardButton(text="⬅️ Назад в админку")]
        ],
        resize_keyboard=True
    )

# === ХЭЛПЕРЫ ===
# купить бота/проект @DmJohnRent
async def get_user(user_id):
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cursor:
            user = await cursor.fetchone()
            if user:
                logger.info(f"User data: {user}")  # Для отладки
            return user

# купить бота/проект @DmJohnRent
async def add_user(user_id, username):
    if not await get_user(user_id):
        async with aiosqlite.connect(DB_FILE) as db:
            await db.execute(
                "INSERT INTO users (user_id, username, balance, flash_balance, is_banned, reg_date) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, username, 0, 0, 0, datetime.now().isoformat())
            )
            await db.commit()

async def get_all_users():
    async with aiosqlite.connect(DB_FILE) as db:
        async with db.execute("SELECT user_id, username, balance, flash_balance, is_banned FROM users") as cursor:
            return await cursor.fetchall()

# купить бота/проект @DmJohnRent
async def update_balance(user_id, amount):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE user_id=?", (amount, user_id))
        await db.commit()

async def update_flash_balance(user_id, amount):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("UPDATE users SET flash_balance = flash_balance + ? WHERE user_id=?", (amount, user_id))
        await db.commit()

async def set_ban(user_id, value: int):
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("UPDATE users SET is_banned = ? WHERE user_id=?", (1 if value else 0, user_id))
        await db.commit()

async def check_ban(message: types.Message):
    user = await get_user(message.from_user.id)
    if user:
        logger.info(f"Check ban for user {message.from_user.id}: is_banned = {user[4]}")
        if user[4]:  # user[4] = is_banned
            await message.answer("🚫 Вы заблокированы.")
            return True
    return False

async def create_deposit(user_id, amount):
    async with aiosqlite.connect(DB_FILE) as db:
        cursor = await db.execute(
            "INSERT INTO deposits (user_id, amount, created_at, ton_address) VALUES (?, ?, ?, ?)",
            (user_id, amount, datetime.now().isoformat(), TON_WALLET)
        )
        await db.commit()
        return cursor.lastrowid

# === ОБРАБОТЧИКИ АДМИН ПАНЕЛИ ===
# купить бота/проект @DmJohnRent
@dp.message(F.text == "💾 Управление бэкапами")
async def backup_management(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ Доступ запрещён.")
        return
    
    await message.answer(
        "💾 <b>Управление резервными копиями</b>\n\n"
        "📥 <b>Скачать базу данных</b> - получить текущую базу\n"
        "🔄 <b>Создать бэкап</b> - создать новую резервную копию\n"
        "📊 <b>Статистика бэкапов</b> - информация о сохраненных копиях\n\n"
        "💡 <i>Автоматические бэкапы создаются каждый час</i>",
        parse_mode="HTML",
        reply_markup=backup_keyboard()
    )

# купить бота/проект @DmJohnRent
@dp.message(F.text == "📥 Скачать базу данных")
async def download_database(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    
    try:
        # Создаем временную копию для отправки
        temp_file = "temp_database.db"
        shutil.copy2(DB_FILE, temp_file)
        
        # Получаем статистику базы
        async with aiosqlite.connect(DB_FILE) as db:
            # Количество пользователей
            async with db.execute("SELECT COUNT(*) FROM users") as cursor:
                users_count = (await cursor.fetchone())[0]
            
            # Количество депозитов
            async with db.execute("SELECT COUNT(*) FROM deposits") as cursor:
                deposits_count = (await cursor.fetchone())[0]
            
            # Общий баланс
            async with db.execute("SELECT SUM(balance) FROM users") as cursor:
                total_balance = (await cursor.fetchone())[0] or 0
        
        caption = (
            f"📊 <b>База данных</b>\n\n"
            f"👥 Пользователей: {users_count}\n"
            f"💸 Депозитов: {deposits_count}\n"
            f"💰 Общий баланс: {total_balance:.3f} TON\n"
            f"🕐 Создана: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
        )
        
        with open(temp_file, 'rb') as file:
            await message.answer_document(
                types.BufferedInputFile(
                    file.read(),
                    filename=f"crypto_flash_db_{datetime.now().strftime('%Y%m%d_%H%M')}.db"
                ),
                caption=caption,
                parse_mode="HTML"
            )
        
        # Удаляем временный файл
        os.remove(temp_file)
        
    except Exception as e:
        logger.error(f"❌ Ошибка при скачивании базы: {e}")
        await message.answer("❌ Ошибка при создании файла для скачивания.")

@dp.message(F.text == "🔄 Создать бэкап")
async def create_backup_manual(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    
    await message.answer("🔄 Создаю резервную копию...")
    backup_file = await create_backup()
    
    if backup_file:
        file_size = os.path.getsize(backup_file) / 1024  # Размер в KB
        await message.answer(
            f"✅ <b>Резервная копия создана!</b>\n\n"
            f"📁 Файл: <code>{os.path.basename(backup_file)}</code>\n"
            f"📏 Размер: {file_size:.1f} KB\n"
            f"🕐 Время: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            parse_mode="HTML"
        )
    else:
        await message.answer("❌ Не удалось создать резервную копию.")

@dp.message(F.text == "📊 Статистика бэкапов")
async def backup_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    
    try:
        backup_files = [f for f in os.listdir(BACKUP_DIR) if f.startswith("backup_") and f.endswith(".db")]
        
        if not backup_files:
            await message.answer("📊 <b>Статистика бэкапов</b>\n\n❌ Резервные копии не найдены.", parse_mode="HTML")
            return
        
        # Сортируем по времени создания
        backup_files.sort()
        latest_backup = backup_files[-1]
        latest_size = os.path.getsize(os.path.join(BACKUP_DIR, latest_backup)) / 1024
        
        # Получаем время создания самого старого бэкапа
        oldest_backup = backup_files[0]
        oldest_time = datetime.strptime(oldest_backup[7:22], "%Y%m%d_%H%M%S")
        
        total_size = sum(os.path.getsize(os.path.join(BACKUP_DIR, f)) for f in backup_files) / 1024
        
        stats_text = (
            f"📊 <b>Статистика бэкапов</b>\n\n"
            f"📁 Всего копий: {len(backup_files)}\n"
            f"📏 Общий размер: {total_size:.1f} KB\n\n"
            f"🕐 <b>Последний бэкап:</b>\n"
            f"📁 {latest_backup}\n"
            f"📏 {latest_size:.1f} KB\n\n"
            f"📅 <b>Первый бэкап:</b>\n"
            f"🕐 {oldest_time.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"💡 <i>Автоочистка: сохраняются последние 24 бэкапа</i>"
        )
        
        await message.answer(stats_text, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"❌ Ошибка при получении статистики бэкапов: {e}")
        await message.answer("❌ Ошибка при получении статистики.")

@dp.message(F.text == "⬅️ Назад в админку")
async def back_to_admin(message: types.Message, state: FSMContext):
    await state.clear()
    await admin_panel(message, state)

# === ОСТАЛЬНЫЕ ОБРАБОТЧИКИ (без изменений) ===
# купить бота/проект @DmJohnRent
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await add_user(message.from_user.id, message.from_user.username)
    is_admin = message.from_user.id == ADMIN_ID
    
    user = await get_user(message.from_user.id)
    logger.info(f"Start command for user {message.from_user.id}, is_banned: {user[4] if user else 'No user'}")
    
    await message.answer_photo(
        photo="https://mir-s3-cdn-cf.behance.net/projects/max_808/45f42a61199527.Y3JvcCwxMjAyLDk0MSwwLDEzMA.png",
        caption=f"👋 Привет, {message.from_user.first_name}!\nДобро пожаловать в *CryptoFlash!* ⚡",
        parse_mode="Markdown",
        reply_markup=main_keyboard(is_admin)
    )

# купить бота/проект @DmJohnRent
@dp.message(F.text == "⬅️ Назад")
async def go_back(message: types.Message, state: FSMContext):
    await state.clear()
    await cmd_start(message, state)

@dp.message(F.text == "💰 Профиль")
async def profile(message: types.Message):
    if await check_ban(message): return
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        return
    reg_date = datetime.fromisoformat(user[5]).strftime("%d.%m.%Y %H:%M")
    text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{user[0]}</code>\n"
        f"💎 Баланс: {user[2]:.3f} TON\n"
        f"⚡ Flash TON: {user[3]:.0f}\n"
        f"📅 Регистрация: {reg_date}"
    )
    await message.answer(text, parse_mode="HTML")

@dp.message(F.text == "🎁 Получить бонус")
async def get_bonus(message: types.Message):
    if await check_ban(message): return
    user = await get_user(message.from_user.id)
    now = datetime.now()
    if user and user[6]:
        try:
            last_time = datetime.fromisoformat(user[6])
            if now - last_time < timedelta(days=1):
                remaining = timedelta(days=1) - (now - last_time)
                h = remaining.seconds // 3600
                m = (remaining.seconds % 3600) // 60
                await message.answer(f"⏳ Уже получали! Попробуйте через {h}ч {m}м.")
                return
        except Exception:
            pass
    await update_balance(message.from_user.id, 0.1)
    async with aiosqlite.connect(DB_FILE) as db:
        await db.execute("UPDATE users SET last_bonus=? WHERE user_id=?", (now.isoformat(), message.from_user.id))
        await db.commit()
    await message.answer("🎁 Вы получили +0.1 TON бонуса!")

@dp.message(F.text == "💸 Пополнить баланс")
async def deposit_start(message: types.Message, state: FSMContext):
    if await check_ban(message): return
    await message.answer("💸 Введите сумму для пополнения (в TON):", reply_markup=back_keyboard())
    await state.set_state(Deposit.waiting_for_amount)

@dp.message(Deposit.waiting_for_amount)
async def process_deposit_amount(message: types.Message, state: FSMContext):
    if message.text.startswith("/") or message.text == "⬅️ Назад":
        await state.clear()
        await cmd_start(message, state)
        return
    
    try:
        amount = float(message.text)
        if amount <= 0:
            raise ValueError
        if amount < 0.1:
            await message.answer("❌ Минимальная сумма пополнения: 0.1 TON")
            return
    except ValueError:
        await message.answer("❌ Введите корректную сумму (число > 0).")
        return
    
    deposit_id = await create_deposit(message.from_user.id, amount)
    
    text = (
        f"💸 <b>Пополнение баланса на {amount:.3f} TON</b>\n\n"
        f"📨 <b>Адрес для отправки:</b>\n"
        f"<code>{TON_WALLET}</code>\n\n"
        f"💡 <b>Инструкция:</b>\n"
        f"1. Отправьте <b>ровно {amount:.3f} TON</b> на указанный адрес\n"
        f"2. Сохраните чек транзакции\n"
        f"3. Средства будут зачислены в течение 5-15 минут\n\n"
        f"🆔 <b>ID депозита:</b> <code>{deposit_id}</code>\n"
        f"👤 <b>Ваш ID:</b> <code>{message.from_user.id}</code>\n\n"
        f"⚠️ <b>Внимание:</b> Отправляйте ТОЧНУЮ сумму! При отправке другой суммы зачисление может задержаться."
    )
    
    await message.answer(text, parse_mode="HTML")
    
    try:
        await bot.send_message(
            ADMIN_ID,
            f"💸 Новый депозит:\n"
            f"👤 Пользователь: @{message.from_user.username} (ID: {message.from_user.id})\n"
            f"💰 Сумма: {amount:.3f} TON\n"
            f"🆔 ID депозита: {deposit_id}"
        )
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления админу: {e}")
    
    await state.clear()

@dp.message(F.text == "💎 Купить Flash TON")
async def buy_flash(message: types.Message):
    if await check_ban(message): return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1000 Flash TON = 1 TON", callback_data="buy_1000")],
        [InlineKeyboardButton(text="5000 Flash TON = 5 TON", callback_data="buy_5000")],
        [InlineKeyboardButton(text="10000 Flash TON = 10 TON", callback_data="buy_10000")],
        [InlineKeyboardButton(text="🎯 Выбрать свое количество", callback_data="buy_custom")],
    ])
    await message.answer(
        "💎 <b>Выберите пакет Flash TON</b>\n\n"
        f"📊 <b>Курс:</b> 1000 Flash TON = 1 TON\n"
        f"💰 <b>Минимальная покупка:</b> {MIN_PAYMENT} TON\n\n"
        "Или выберите свое количество:", 
        parse_mode="HTML",
        reply_markup=kb
    )

# купить бота/проект @DmJohnRent
@dp.callback_query(F.data.startswith("buy_"))
async def process_flash_buy(callback: types.CallbackQuery, state: FSMContext):
    if callback.data == "buy_custom":
        await callback.message.answer(
            f"💎 <b>Покупка Flash TON</b>\n\n"
            f"📊 <b>Курс:</b> 1000 Flash TON = 1 TON\n"
            f"💰 <b>Минимальная покупка:</b> {MIN_PAYMENT} TON\n\n"
            f"Введите количество Flash TON для покупки:",
            parse_mode="HTML",
            reply_markup=back_keyboard()
        )
        await state.set_state(BuyFlashCustom.waiting_for_amount)
        await callback.answer()
        return
    
    user = await get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Пользователь не найден.", show_alert=True)
        return
    
    flash_amount = int(callback.data.split("_")[1])
    ton_cost = flash_amount / FLASH_TON_RATE
    
    if user[2] < ton_cost:
        await callback.answer("❌ Недостаточно средств на балансе.", show_alert=True)
        return
    
    await update_balance(callback.from_user.id, -ton_cost)
    await update_flash_balance(callback.from_user.id, flash_amount)
    await callback.answer(f"✅ Вы купили {flash_amount:,} Flash TON за {ton_cost:.3f} TON!", show_alert=True)
    
    await callback.message.edit_text(
        f"✅ <b>Покупка завершена!</b>\n\n"
        f"💎 <b>Куплено:</b> {flash_amount:,} Flash TON\n"
        f"💰 <b>Списано:</b> {ton_cost:.3f} TON\n"
        f"💼 <b>Новый баланс:</b> {user[2] - ton_cost:.3f} TON\n"
        f"⚡ <b>Flash TON:</b> {user[3] + flash_amount:,}",
        parse_mode="HTML"
    )

@dp.message(BuyFlashCustom.waiting_for_amount)
async def process_custom_flash_amount(message: types.Message, state: FSMContext):
    if message.text.startswith("/") or message.text == "⬅️ Назад":
        await state.clear()
        await cmd_start(message, state)
        return
    
    try:
        flash_amount = int(message.text)
        if flash_amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректное количество Flash TON (целое число > 0).")
        return
    
    ton_cost = flash_amount / FLASH_TON_RATE
    
    if ton_cost < MIN_PAYMENT:
        min_flash = MIN_PAYMENT * FLASH_TON_RATE
        await message.answer(
            f"❌ <b>Минимальная покупка:</b> {min_flash:,} Flash TON ({MIN_PAYMENT} TON)\n"
            f"💡 Попробуйте ввести большее количество.",
            parse_mode="HTML"
        )
        return
    
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        await state.clear()
        return
    
    if user[2] < ton_cost:
        await message.answer(
            f"❌ <b>Недостаточно средств</b>\n\n"
            f"💼 <b>Ваш баланс:</b> {user[2]:.3f} TON\n"
            f"💰 <b>Нужно:</b> {ton_cost:.3f} TON\n"
            f"💸 <b>Не хватает:</b> {ton_cost - user[2]:.3f} TON",
            parse_mode="HTML"
        )
        await state.clear()
        return
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить покупку", callback_data=f"confirm_custom_{flash_amount}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_custom")]
    ])
    
    await message.answer(
        f"💎 <b>Подтверждение покупки</b>\n\n"
        f"📊 <b>Количество Flash TON:</b> {flash_amount:,}\n"
        f"💰 <b>Стоимость:</b> {ton_cost:.3f} TON\n"
        f"💼 <b>Текущий баланс:</b> {user[2]:.3f} TON\n"
        f"⚡ <b>Текущий Flash TON:</b> {user[3]:,}\n"
        f"💼 <b>Баланс после покупки:</b> {user[2] - ton_cost:.3f} TON\n"
        f"⚡ <b>Flash TON после покупки:</b> {user[3] + flash_amount:,}\n\n"
        f"Подтверждаете покупку?",
        parse_mode="HTML",
        reply_markup=kb
    )
    
    await state.clear()

@dp.callback_query(F.data.startswith("confirm_custom_"))
async def confirm_custom_purchase(callback: types.CallbackQuery):
    flash_amount = int(callback.data.split("_")[2])
    ton_cost = flash_amount / FLASH_TON_RATE
    
    user = await get_user(callback.from_user.id)
    if not user:
        await callback.answer("❌ Пользователь не найден.", show_alert=True)
        return
    
    if user[2] < ton_cost:
        await callback.answer("❌ Недостаточно средств на балансе.", show_alert=True)
        return
    
    await update_balance(callback.from_user.id, -ton_cost)
    await update_flash_balance(callback.from_user.id, flash_amount)
    
    await callback.message.edit_text(
        f"✅ <b>Покупка завершена!</b>\n\n"
        f"💎 <b>Купили Flash TON:</b> {flash_amount:,}\n"
        f"💰 <b>Стоимость:</b> {ton_cost:.3f} TON\n"
        f"💼 <b>Новый баланс:</b> {user[2] - ton_cost:.3f} TON\n"
        f"⚡ <b>Новый Flash TON:</b> {user[3] + flash_amount:,}\n\n"
        f"🎉 <b>Спасибо за покупку!</b>",
        parse_mode="HTML"
    )
    
    await callback.answer(f"✅ Куплено {flash_amount:,} Flash TON!")

@dp.callback_query(F.data == "cancel_custom")
async def cancel_custom_purchase(callback: types.CallbackQuery):
    await callback.message.edit_text("❌ Покупка отменена.")
    await callback.answer()

@dp.message(F.text == "🏦 Вывести Flash TON")
async def withdraw_start(message: types.Message, state: FSMContext):
    if await check_ban(message): return
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        return
    
    if user[3] <= 0:
        await message.answer("❌ У вас нет Flash TON для вывода.")
        return
        
    await message.answer("Введите адрес TON кошелька:", reply_markup=back_keyboard())
    await state.set_state(Withdraw.waiting_for_address)

@dp.message(Withdraw.waiting_for_address)
async def process_withdraw_address(message: types.Message, state: FSMContext):
    if message.text.startswith("/") or message.text == "⬅️ Назад":
        await state.clear()
        await cmd_start(message, state)
        return
    if not message.text.startswith("UQ"):
        await message.answer("❌ Неверный адрес TON. Должен начинаться с 'UQ'.")
        return
    await state.update_data(address=message.text)
    await message.answer("Введите количество Flash TON для вывода:")
    await state.set_state(Withdraw.waiting_for_amount)

@dp.message(Withdraw.waiting_for_amount)
async def process_withdraw_amount(message: types.Message, state: FSMContext):
    if message.text.startswith("/") or message.text == "⬅️ Назад":
        await state.clear()
        await cmd_start(message, state)
        return
    try:
        flash_amount = int(message.text)
        if flash_amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректное количество (целое число > 0).")
        return
        
    user = await get_user(message.from_user.id)
    if user[3] < flash_amount:
        await message.answer("❌ Недостаточно Flash TON.")
        await state.clear()
        return
        
    data = await state.get_data()
    address = data.get("address")
    
    ton_amount = flash_amount / FLASH_TON_RATE
    
    await update_flash_balance(message.from_user.id, -flash_amount)
    
    await message.answer(
        f"✅ Заявка на вывод {flash_amount:,} Flash TON ({ton_amount:.3f} TON) отправлена.\n<code>{address}</code>",
        parse_mode="HTML"
    )
    try:
        await bot.send_message(
            ADMIN_ID,
            f"💸 Вывод Flash TON от @{message.from_user.username}\n"
            f"⚡ Flash TON: {flash_amount:,}\n"
            f"💰 TON: {ton_amount:.3f}\n"
            f"📧 Адрес: {address}"
        )
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления админу: {e}")
    await state.clear()

@dp.message(F.text == "🛠 Админ панель")
async def admin_panel(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ Доступ запрещён.")
        return
    await state.clear()
    await message.answer("🛠 Админ панель:", reply_markup=admin_keyboard())

# купить бота/проект @DmJohnRent
@dp.message(F.text == "👥 Пользователи")
async def admin_list_users(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    users = await get_all_users()
    if not users:
        await message.answer("Нет пользователей.")
        return
    text = "👥 <b>Все пользователи:</b>\n\n"
    for u in users:
        text += f"ID: <code>{u[0]}</code> | @{u[1]} | Баланс: {u[2]:.3f} TON | Flash TON: {u[3]:,} | {'Заблокирован' if u[4] else 'Активен'}\n"
    await message.answer(text, parse_mode="HTML")

@dp.message(F.text == "💰 Пополнить/Списать баланс")
async def admin_edit_balance_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("Введите ID пользователя для изменения баланса:", reply_markup=back_keyboard())
    await state.set_state(AdminEditBalance.target_user)

@dp.message(AdminEditBalance.target_user)
async def admin_edit_balance_user(message: types.Message, state: FSMContext):
    if message.text == "⬅️ Назад":
        await state.clear()
        await admin_panel(message, state)
        return
    try:
        user_id = int(message.text)
    except ValueError:
        await message.answer("❌ Введите корректный ID пользователя.")
        return
    user = await get_user(user_id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        return
    await state.update_data(target_user=user_id)
    await message.answer("Введите сумму для изменения баланса (положительное число = пополнение, отрицательное = списание):")
    await state.set_state(AdminEditBalance.waiting_for_amount)

@dp.message(AdminEditBalance.waiting_for_amount)
async def admin_edit_balance_amount(message: types.Message, state: FSMContext):
    try:
        amount = float(message.text)
    except ValueError:
        await message.answer("❌ Введите корректное число.")
        return
    data = await state.get_data()
    user_id = data.get("target_user")
    if not user_id:
        await message.answer("❌ Ошибка. Попробуйте заново.")
        await state.clear()
        return
    await update_balance(user_id, amount)
    await message.answer(f"✅ Баланс пользователя ID {user_id} изменён на {amount:.3f} TON.", reply_markup=admin_keyboard())
    await state.clear()

@dp.message(F.text == "🚫 Блокировка/Разблокировка")
async def admin_block_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("Введите ID пользователя для блокировки/разблокировки:", reply_markup=back_keyboard())
    await state.set_state(AdminBlockUser.waiting_for_user_id)

@dp.message(AdminBlockUser.waiting_for_user_id)
async def admin_block_process(message: types.Message, state: FSMContext):
    if message.text == "⬅️ Назад":
        await state.clear()
        await admin_panel(message, state)
        return
    try:
        user_id = int(message.text)
    except ValueError:
        await message.answer("❌ Введите корректный ID пользователя.")
        return
    user = await get_user(user_id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        return
    new_status = 0 if user[4] else 1
    await set_ban(user_id, new_status)
    status_text = "разблокирован" if new_status == 0 else "заблокирован"
    await message.answer(f"✅ Пользователь {user_id} {status_text}.")
    try:
        await bot.send_message(user_id, f"⚠️ Администратор { 'заблокировал' if new_status else 'разблокировал' } ваш аккаунт.")
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления пользователю: {e}")
    await state.clear()

# === ЗАПУСК ===
# купить бота/проект @DmJohnRent
async def main():
    await init_db()
    logger.info("✅ Бот запущен!")
    
    # Запускаем задачу авто-бэкапа
    asyncio.create_task(auto_backup_task())
    logger.info("✅ Задача авто-бэкапа запущена")
    
    # Бесконечный цикл с переподключением
    while True:
        try:
            await dp.start_polling(bot, skip_updates=True)
        except Exception as e:
            logger.error(f"❌ Произошла ошибка: {e}")
            logger.info("🔄 Перезапуск через 10 секунд...")
            await asyncio.sleep(10)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка при запуске: {e}")
