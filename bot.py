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
        ("Раскрыл кражу велосипеда по горячим следам.", 12),
        ("Помог найти потерявшегося ребёнка.", 15),
        ("Задержал пьяного дебошира.", 10),
        ("Провёл профилактическую беседу с подростками.", 5),
        ("Раскрыл серию краж из автомобилей.", 20),
        ("Помог эвакуировать людей из задымлённого здания.", 15),
        ("Задержал угонщика автомобиля.", 20),
        ("Раскрыл дело о распространении наркотиков в районе.", 25),
        ("Помог раскрыть мошенничество с банковскими картами.", 20),
        ("Обезвредил агрессивную собаку на улице.", 10),
        ("Помог вернуть украденный телефон владельцу.", 12),
        ("Раскрыл дело о вандализме (разбитые остановки).", 15),
        ("Задержал группу подростков, портящих имущество.", 15),
        ("Помог раскрыть квартирную кражу по камерам наблюдения.", 20),
        ("Остановил драку в баре.", 15),
        ("Раскрыл дело о незаконной торговле алкоголем.", 20),
        ("Помог найти свидетелей ДТП.", 10),
        ("Задержал рецидивиста, находящегося в розыске.", 30),
        ("Раскрыл дело о мошенничестве с недвижимостью.", 25),
        ("Помог раскрыть дело о домашнем насилии.", 20),
        ("Провёл успешную операцию по задержанию группы автоугонщиков.", 35),
        ("Раскрыл дело о подделке документов.", 20),
        ("Помог раскрыть серию телефонных мошенничеств.", 25),
        ("Задержал вооружённого грабителя магазина.", 30),
        ("Раскрыл дело о незаконном обороте оружия.", 35),
        ("Помог раскрыть дело о коррупции в мелкой организации.", 30),
        ("Провёл успешное задержание наркоторговца.", 40),
        ("Раскрыл дело о краже из банкомата.", 35),
        ("Помог раскрыть дело о торговле запрещёнными веществами.", 40),
        ("Задержал серийного вора, орудовавшего в районе.", 45),
        ("Раскрыл дело о мошенничестве с пенсионными накоплениями.", 40),
        ("Провёл операцию по освобождению заложников (учебная/игровая).", 50),
        ("Помог раскрыть дело о заказном убийстве (в рамках игры).", 60),
        ("Раскрыл международную преступную схему (игровая).", 70),
        ("Помог предотвратить теракт (игровая ситуация).", 80),
        ("Задержал лидера крупной преступной группировки (игровая).", 100),
        ("Провёл успешное расследование по делу о киберпреступности.", 45),
        ("Помог раскрыть дело о торговле людьми (игровая).", 60),
        ("Раскрыл дело о крупном мошенничестве с госзакупками (игровое).", 70),
        ("Провёл операцию по задержанию банды фальшивомонетчиков.", 50),
        ("Помог раскрыть дело о похищении человека (игровое).", 60),
        ("Раскрыл дело о шпионаже (игровая миссия).", 80),
        ("Провёл успешное расследование по делу о коррупции в полиции (игровое).", 70),
        ("Помог предотвратить покушение на высокопоставленное лицо (игровое).", 90),
        ("Раскрыл заговор против государства (игровая спецоперация).", 100),
    ],
    "bandit": [
        ("Угнал оставленный без присмотра велосипед.", 5),
        ("Вымогал деньги у прохожего (мелкая сумма).", 7),
        ("Украл телефон из незапертой машины.", 10),
        ("Разбил стекло в ларьке.", 5),
        ("Украл продукты из магазина.", 8),
        ("Угнал автомобиль (старый, дешёвый).", 15),
        ("Вымогал «дань» у мелкого торговца.", 12),
        ("Украл кошелёк в толпе.", 10),
        ("Продал поддельные сигареты.", 10),
        ("Угнал мотоцикл.", 15),
        ("Взял «заказ» на кражу дорогой техники из квартиры.", 20),
        ("Ограбил небольшой магазин (без оружия).", 25),
        ("Украл катализатор с автомобиля.", 15),
        ("Вымогал крупную сумму у предпринимателя.", 30),
        ("Ограбил банкомат (вскрытие, без взлома).", 35),
        ("Украл партию алкоголя со склада.", 25),
        ("Угнал грузовик с товаром.", 30),
        ("Ограбил ломбард.", 35),
        ("Взял «заказ» на угон дорогого автомобиля.", 40),
        ("Организовал подпольный игорный клуб.", 40),
        ("Ограбил ювелирный магазин (без жертв).", 50),
        ("Взял «заказ» на кражу ценной картины.", 60),
        ("Ограбил инкассаторскую машину (игровая ситуация).", 70),
        ("Организовал канал сбыта краденых запчастей.", 50),
        ("Взял «заказ» на устранение конкурента (игровая ситуация).", 60),
        ("Ограбил склад с электроникой.", 60),
        ("Взял «заказ» на кражу секретных документов.", 70),
        ("Ограбил казино (игровая спецоперация).", 80),
        ("Взял «заказ» на похищение человека (игровая ситуация).", 90),
        ("Ограбил банк (игровая спецоперация).", 100),
        ("Организовал сеть по продаже поддельных документов.", 50),
        ("Взял «заказ» на кражу оружия со склада.", 70),
        ("Ограбил фуру с дорогими товарами.", 60),
        ("Взял «заказ» на поджог бизнеса конкурента.", 50),
        ("Организовал подпольный цех по производству алкоголя.", 60),
        ("Взял «заказ» на кражу крупной партии наркотиков.", 80),
        ("Ограбил склад с медикаментами.", 60),
        ("Взял «заказ» на кражу данных с сервера компании.", 70),
        ("Ограбил склад с оружием (игровая ситуация).", 90),
        ("Взял «заказ» на убийство полицейского (игровая ситуация).", 100),
        ("Организовал сеть по сбыту краденых телефонов.", 40),
        ("Взял «заказ» на кражу дорогого антиквариата.", 70),
        ("Ограбил склад с бытовой техникой.", 50),
        ("Взял «заказ» на запугивание свидетеля.", 40),
        ("Организовал подпольный тотализатор.", 50),
        ("Взял «заказ» на кражу серверного оборудования.", 70),
        ("Сорвал крупную сделку конкурентов.", 60),
        ("Сжёг склад конкурирующей банды.", 80),
        ("Сверг лидера другой банды и захватил территорию.", 100),
    ],
}

FAIL_TASKS = {
    "cop": [
        ("Упустил преступника во время погони.", -5),
        ("Получил жалобу от гражданина за грубое обращение.", -5),
        ("Напарник подставил под удар, пришлось отступить.", -8),
        ("Улики оказались недействительными, дело закрыто.", -10),
        ("Свидетель отказался давать показания, дело провалено.", -8),
        ("Превысил полномочия при задержании, выговор от начальства.", -10),
        ("Попал в засаду бандитов, еле выбрался.", -12),
        ("Ошибся адресом при обыске, скандал с жильцами.", -8),
        ("Потерял служебное удостоверение.", -7),
        ("Сломал казённое оборудование при погоне.", -6),
        ("Задержал не того человека, пришлось отпустить.", -8),
        ("Бандиты подкупили свидетелей, дело рассыпалось.", -12),
        ("Получил травму при задержании, отстранён от дежурства.", -15),
        ("Допустил утечку информации о готовящейся операции.", -15),
        ("Преступник сбежал прямо из-под стражи.", -20),
        ("Нарушил процедуру при обыске, доказательства признаны незаконными.", -12),
        ("Попался на взятке, служебное расследование.", -20),
        ("Упустил крупного наркоторговца из-за бюрократических ошибок.", -18),
        ("Засада провалилась — бандиты были предупреждены.", -15),
        ("Потерял важного информатора из-за халатности.", -15),
        ("Случайно раскрыл личность агента под прикрытием.", -20),
        ("Обвиняемый вышел на свободу из-за ошибки в протоколе.", -12),
        ("Во время рейда бандиты успели уничтожить улики.", -10),
        ("Начальство урезало финансирование операции в последний момент.", -8),
        ("Коллега оказался предателем, операция провалена.", -25),
        ("Получил ранение при перестрелке.", -18),
        ("Машина сломалась в погоне, преступник скрылся.", -7),
        ("Камеры наблюдения оказались сломаны, улик нет.", -8),
        ("Ордер на обыск отозвали в последний момент.", -10),
        ("Провалил проверку на детекторе лжи при внутреннем расследовании.", -22),
    ],
    "bandit": [
        ("Попался на краже, еле унёс ноги.", -5),
        ("Заказчик отказался платить за работу.", -8),
        ("Подельник сдал полиции, пришлось залечь на дно.", -15),
        ("Облава, пришлось бросить всё и бежать.", -12),
        ("Товар оказался палёным, потерял деньги.", -8),
        ("Жертва оказала сопротивление, пришлось отступить.", -7),
        ("Навёл на себя лишнее внимание полиции.", -10),
        ("Конкуренты перехватили груз.", -15),
        ("Сигнализация сработала раньше времени, пришлось бежать.", -10),
        ("Камера зафиксировала лицо, пришлось срочно менять схему.", -12),
        ("Свой же человек обокрал при дележе.", -10),
        ("Покупатель оказался копом под прикрытием.", -20),
        ("Машина для отхода сломалась в самый неподходящий момент.", -8),
        ("Жертва опознала по голосу, пришлось залечь.", -12),
        ("Охранник оказался крепче, чем казалось.", -10),
        ("Полиция нашла схрон с товаром.", -18),
        ("Попал под чужую разборку, потерял всё при себе.", -12),
        ("Крыша потребовала увеличить долю под угрозой.", -15),
        ("Ограбление сорвалось — внутри оказалось больше охраны.", -15),
        ("Информатор оказался двойным агентом.", -20),
        ("При отходе попал в ДТП, засветился перед свидетелями.", -10),
        ("Конкурирующая банда поставила на счётчик.", -18),
        ("Товар при перевозке конфисковали на посту.", -15),
        ("Напарник струсил в последний момент, план рухнул.", -10),
        ("Жертва оказалась связана с серьёзными людьми.", -20),
        ("Сорвался с высоты при проникновении, получил травму.", -12),
        ("Ложная наводка — в хранилище оказалось пусто.", -8),
        ("Полиция устроила облаву именно в нужном районе.", -15),
        ("Покупатель расплатился фальшивками.", -10),
        ("Предал доверие смотрящего, репутация подмочена.", -25),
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

        columns = {
            row[1]
            for row in con.execute("PRAGMA table_info(players)").fetchall()
        }

        if "duel_wins" not in columns:
            con.execute(
                "ALTER TABLE players ADD COLUMN duel_wins INTEGER NOT NULL DEFAULT 0"
            )

        if "duel_losses" not in columns:
            con.execute(
                "ALTER TABLE players ADD COLUMN duel_losses INTEGER NOT NULL DEFAULT 0"
            )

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
        f"Опыт: {experience}\n"
        f"Побед в стычках: {player['duel_wins']}\n"
        f"Поражений в стычках: {player['duel_losses']}"
    )
    
@dp.message(Command("топ"))
async def top_players(message: Message):
    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row
        players = con.execute("""
            SELECT name, side, experience, duel_wins, duel_losses
            FROM players
            ORDER BY experience DESC, duel_wins DESC, name COLLATE NOCASE
            LIMIT 10
        """).fetchall()

    if not players:
        await message.answer("Пока в игре нет игроков.")
        return

    lines = ["🏆 ТОП-10 ИГРОКОВ\n"]

    for place, player in enumerate(players, start=1):
        icon = "👮" if player["side"] == "cop" else "🦹"
        rank = get_rank(player["side"], player["experience"])

        lines.append(
            f"{place}. {icon} {player['name']} — {player['experience']} опыта\n"
            f"   {rank} · Побед: {player['duel_wins']} · "
            f"Поражений: {player['duel_losses']}"
        )

    await message.answer("\n".join(lines))
    
@dp.message(Command("работать"))
async def work(message: Message):
    if not message.from_user:
        return

    player = get_player(message.from_user.id)

    if not player:
        await message.answer("Сначала начни игру командой /start.")
        return

    now = int(time.time())

    if player["job_due"] is not None:
        remaining = max(0, player["job_due"] - now)

        if remaining > 0:
            await message.answer(
                f"⏳ Ты ещё не закончил предыдущее задание.\n"
                f"Осталось: {remaining} сек."
            )
        else:
            await message.answer("⏳ Подводим итоги задания...")

        return

    side = player["side"]
    district = random.choice(DISTRICTS)
    due = now + WORK_DURATION

    with sqlite3.connect(DB_PATH) as con:
        con.row_factory = sqlite3.Row

        rival = con.execute("""
            SELECT user_id, name, side, experience
            FROM players
            WHERE side != ?
              AND job_district = ?
              AND job_due > ?
              AND user_id != ?
              AND job_chat_id = ?
            ORDER BY RANDOM()
            LIMIT 1
        """, (
            side,
            district,
            now,
            message.from_user.id,
            message.chat.id
        )).fetchone()

        con.execute("""
            UPDATE players
            SET job_chat_id = ?, job_district = ?, job_due = ?
            WHERE user_id = ?
        """, (
            message.chat.id,
            district,
            due,
            message.from_user.id
        ))

        if side == "cop":
            action = "отправился на задание"
        else:
            action = "отправился на мокруху"

        text = (
            f"👤 {player['name']}\n\n"
            f"📍 Район: {district}\n"
            f"🚶 Ты {action}.\n"
            f"⏳ Время выполнения: {WORK_DURATION} сек."
        )

        if rival:
            my_xp = player["experience"]
            rival_xp = rival["experience"]

            if my_xp > rival_xp:
                winner_id = message.from_user.id
                loser_id = rival["user_id"]
                result = f"🏆 Победитель: {player['name']}"

            elif rival_xp > my_xp:
                winner_id = rival["user_id"]
                loser_id = message.from_user.id
                result = f"🏆 Победитель: {rival['name']}"

            else:
                winner_id = None
                loser_id = None
                result = "🤝 Ничья!"

            if winner_id is not None:
                con.execute("""
                    UPDATE players
                    SET duel_wins = duel_wins + 1
                    WHERE user_id = ?
                """, (winner_id,))

                con.execute("""
                    UPDATE players
                    SET duel_losses = duel_losses + 1
                    WHERE user_id = ?
                """, (loser_id,))

            text += (
                f"\n\n⚔️ СТЫЧКА В РАЙОНЕ!\n\n"
                f"👤 {player['name']} — {my_xp} опыта\n"
                f"🆚\n"
                f"👤 {rival['name']} — {rival_xp} опыта\n\n"
                f"{result}"
            )

        con.commit()

    await message.answer(text)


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

    print("✅ База данных подключена.", flush=True)

    jobs_task = asyncio.create_task(finish_jobs())

    print("✅ Система заданий запущена.", flush=True)

    vk_task = None

    try:
        from vk_bot import run_vk_bot

        vk_task = asyncio.create_task(run_vk_bot())

        print("✅ Модуль ВКонтакте загружен.", flush=True)

    except Exception as error:
        print(
            f"❌ Ошибка загрузки VK: {error}",
            flush=True
        )

    print("🔄 Запуск Telegram-бота...", flush=True)

    try:
        await dp.start_polling(bot)

    finally:
        jobs_task.cancel()

        tasks = [jobs_task]

        if vk_task is not None:
            vk_task.cancel()
            tasks.append(vk_task)

        await asyncio.gather(
            *tasks,
            return_exceptions=True
        )


if __name__ == "__main__":
    asyncio.run(main())
