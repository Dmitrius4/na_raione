import asyncio
import os
import random
import sqlite3
import time

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv


load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise RuntimeError("Не найден BOT_TOKEN. Проверь файл .env")

DB_PATH = "game.db"
WORK_DURATION = 60 * 60  # один час


# На первом запуске здесь небольшая выборка для проверки механики.
# Позже заменим её полными списками из твоих сообщений.
DISTRICTS = [
    "Центр",
    "Старый город",
    "Промышленный",
    "Порт",
    "Спальный район",
    "Рынок",
    "Университетский городок",
    "Трущобы",
    "Элитный квартал",
    "Железнодорожный вокзал",
    "Набережная",
    "Гаражный кооператив",
    "ТЦ «Галактика»",
    "Кольцевая развязка",
    "Кладбище",
    "Мебельная фабрика",
    "Автосалон «Люкс»",
    "Больничный городок",
    "Стадион «Арена»",
    "Заброшенная стройка",
]

SUCCESS_TASKS = {
    "cop": [
        ("Патрулировал район и предотвратил мелкое хулиганство.", 5),
        ("Помог пожилому человеку, потерявшему документы.", 5),
        ("Оштрафовал водителя за превышение скорости.", 7),
        ("Задержал карманника в общественном транспорте.", 10),
    ],
    "bandit": [
        ("Угнал оставленный без присмотра велосипед.", 5),
        ("Вымогал деньги у прохожего (мелкая сумма).", 7),
        ("Украл телефон из незапертой машины.", 10),
        ("Разбил стекло в ларьке.", 5),
    ],
}

FAIL_TASKS = {
    "cop": [
        ("Упустил преступника во время погони.", -5),
        ("Получил жалобу от гражданина за грубое обращение.", -5),
        ("Улики оказались недействительными, дело закрыто.", -10),
    ],
    "bandit": [
        ("Попался на краже, еле унёс ноги.", -5),
        ("Заказчик отказался платить за работу.", -8),
        ("Подельник сдал полиции, пришлось залечь на дно.", -15),
    ],
}

RANKS = {
    "cop": [
        (0, "Кадет"),
        (50, "Патрульный"),
        (150, "Сержант"),
        (300, "Детектив"),
        (600, "Лейтенант"),
        (1000, "Капитан"),
        (1500, "Майор"),
        (2500, "Подполковник"),
        (4000, "Полковник"),
        (7000, "Генерал"),
    ],
    "bandit": [
        (0, "Шестёрка"),
        (50, "Гопник"),
        (150, "Боец"),
        (300, "Бригадир"),
        (600, "Авторитет"),
        (1000, "Смотрящий"),
        (1500, "Положенец"),
        (2500, "Вор в законе"),
        (4000, "Смотрящий за городом"),
        (7000, "Крёстный отец"),
    ],
}


def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                side TEXT NOT NULL,
                experience INTEGER NOT NULL DEFAULT 0,
                job_chat_id INTEGER,
                job_district TEXT,
                job_due INTEGER
            )
        """)
        con.commit()


def get_player(user_id: int):
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        return con.execute(
            "SELECT * FROM players WHERE user_id = ?", (user_id,)
        ).fetchone()


def register_player(user_id: int, name: str, side: str):
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            INSERT INTO players (user_id, name, side, experience)
            VALUES (?, ?, ?, 0)
            ON CONFLICT(user_id) DO UPDATE SET name = excluded.name
        """, (user_id, name, side))
        con.commit()


def get_rank(side: str, experience: int) -> str:
    rank = RANKS[side][0][1]
    for threshold, title in RANKS[side]:
        if experience >= threshold:
            rank = title
    return rank


def side_name(side: str) -> str:
    return "Полицейский" if side == "cop" else "Бандит"


def choose_side_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👮 Полицейский", callback_data="side:cop"),
            InlineKeyboardButton(text="🦹 Бандит", callback_data="side:bandit"),
        ]
    ])


bot = Bot(TOKEN)
dp = Dispatcher()


@dp.message(Command("start"))
async def start(message: Message):
    if not message.from_user:
        return

    await message.answer(
        "Добро пожаловать в игру «На районе»!\nВыбери сторону:",
        reply_markup=choose_side_keyboard(),
    )


@dp.callback_query(F.data.startswith("side:"))
async def choose_side(callback: CallbackQuery):
    if not callback.from_user:
        return

    side = callback.data.split(":", 1)[1]
    if side not in ("cop", "bandit"):
        await callback.answer("Неизвестная сторона", show_alert=True)
        return

    name = callback.from_user.full_name
    register_player(callback.from_user.id, name, side)

    await callback.message.answer(
        f"{name}, ты вступил в игру как: {side_name(side)}.\n"
        "Команды: /работать и /профиль"
    )
    await callback.answer()


@dp.message(Command("профиль"))
async def profile(message: Message):
    if not message.from_user:
        return

    player = get_player(message.from_user.id)
    if not player:
        await message.answer("Сначала начни игру командой /start.")
        return

    side = player["side"]
    experience = player["experience"]
    rank = get_rank(side, experience)

    await message.answer(
        "📁 ЛИЧНОЕ ДЕЛО\n\n"
        f"Имя: {player['name']}\n"
        f"Статус: {side_name(side)}\n"
        f"Звание: {rank}\n"
        f"Опыт: {experience}"
    )


@dp.message(Command("работать"))
async def work(message: Message):
    if not message.from_user:
        return

    player = get_player(message.from_user.id)
    if not player:
        await message.answer("Сначала начни игру командой /start.")
        return

    if player["job_due"] is not None:
        await message.answer("Ты ещё не закончил предыдущее задание.")
        return

    side = player["side"]
    district = random.choice(DISTRICTS)
    due = int(time.time()) + WORK_DURATION

    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            UPDATE players
            SET job_chat_id = ?, job_district = ?, job_due = ?
            WHERE user_id = ?
        """, (message.chat.id, district, due, message.from_user.id))
        con.commit()

    action = "отправился на задание" if side == "cop" else "отправился на мокруху"
    await message.answer(
        f"{player['name']}, ты {action} в район «{district}».\n"
        "Результат будет через час."
    )


async def finish_jobs():
    """Проверяет задания, срок которых уже истёк."""
    while True:
        now = int(time.time())

        with sqlite3.connect(DB_PATH) as con:
            con.row_factory = sqlite3.Row
            jobs = con.execute("""
                SELECT * FROM players
                WHERE job_due IS NOT NULL AND job_due <= ?
            """, (now,)).fetchall()

            for player in jobs:
                side = player["side"]

                # 70% шанс на успех, 30% — на провал.
                success = random.random() < 0.70
                task, change = random.choice(
                    SUCCESS_TASKS[side] if success else FAIL_TASKS[side]
                )

                old_xp = player["experience"]
                new_xp = max(0, old_xp + change)
                actual_change = new_xp - old_xp

                con.execute("""
                    UPDATE players
                    SET experience = ?,
                        job_chat_id = NULL,
                        job_district = NULL,
                        job_due = NULL
                    WHERE user_id = ?
                """, (new_xp, player["user_id"]))

                outcome = "Успешное задание" if success else "Провал задания"
                if actual_change >= 0:
                    xp_text = f"Получено {actual_change} опыта."
                else:
                    xp_text = f"Потеряно {-actual_change} опыта."

                try:
                    await bot.send_message(
                        player["job_chat_id"],
                        f"📍 Район: {player['job_district']}\n"
                        f"{outcome}!\n{task}\n{xp_text}\n"
                        f"Всего опыта: {new_xp}"
                    )
                except Exception as error:
                    print(f"Не удалось отправить результат задания: {error}")

            con.commit()

        await asyncio.sleep(5)


async def main():
    init_db()
    asyncio.create_task(finish_jobs())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
