import asyncio
import json
import os
import secrets

import aiohttp
from dotenv import load_dotenv


load_dotenv()

VK_TOKEN = os.getenv("VK_TOKEN")
VK_GROUP_ID = os.getenv("VK_GROUP_ID")

VK_API_VERSION = "5.199"
VK_API_URL = "https://api.vk.com/method/"


# ==========================================
# РАБОТА С VK API
# ==========================================

async def vk_api(session, method, **params):
    params["access_token"] = VK_TOKEN
    params["v"] = VK_API_VERSION

    async with session.post(
        VK_API_URL + method,
        data=params,
        timeout=aiohttp.ClientTimeout(total=20),
    ) as response:
        response.raise_for_status()
        data = await response.json()

    if "error" in data:
        error = data["error"]
        code = error.get("error_code")
        description = error.get("error_msg")

        raise RuntimeError(
            f"VK API [{code}]: {description}"
        )

    return data["response"]


# ==========================================
# КЛАВИАТУРА
# ==========================================

def main_keyboard():
    keyboard = {
        "one_time": False,
        "buttons": [
            [
                {
                    "action": {
                        "type": "text",
                        "label": "💼 Работать"
                    },
                    "color": "positive"
                },
                {
                    "action": {
                        "type": "text",
                        "label": "📁 Профиль"
                    },
                    "color": "primary"
                }
            ],
            [
                {
                    "action": {
                        "type": "text",
                        "label": "🏆 Топ"
                    },
                    "color": "primary"
                },
                {
                    "action": {
                        "type": "text",
                        "label": "📖 Помощь"
                    },
                    "color": "secondary"
                }
            ]
        ]
    }

    return json.dumps(keyboard, ensure_ascii=False)


# ==========================================
# ОТПРАВКА СООБЩЕНИЙ
# ==========================================

async def send_message(session, peer_id, text, keyboard=None):
    params = {
        "peer_id": peer_id,
        "message": text,
        "random_id": secrets.randbelow(2147483646) + 1
    }

    if keyboard is not None:
        params["keyboard"] = keyboard

    return await vk_api(
        session,
        "messages.send",
        **params
    )


# ==========================================
# ОБРАБОТКА СООБЩЕНИЙ
# ==========================================

async def handle_message(session, message):
    peer_id = message.get("peer_id")
    user_id = message.get("from_id")
    text = message.get("text", "").strip().lower()

    if not peer_id or not user_id:
        return

    if user_id <= 0 or message.get("out"):
        return

    is_chat = peer_id >= 2000000000

    keyboard = None if is_chat else main_keyboard()

    # Убираем упоминание сообщества в начале команды.
    if text.startswith(
        (f"[club{VK_GROUP_ID}|", f"[public{VK_GROUP_ID}|")
    ):
        text = text.partition("]")[2].lstrip(" ,:")

    # Команда начала игры.

    if text in (
        "начать",
        "старт",
        "start",
        "/start",
        "/начать"
    ):
        await send_message(
            session,
            peer_id,
            "🏙 НА РАЙОНЕ\n\n"
            "Добро пожаловать в криминальную RPG!\n\n"
            "👮 Встань на сторону закона.\n"
            "🦹 Или стань частью преступного мира.\n\n"
            "⚔️ Участвуй в стычках.\n"
            "⭐ Зарабатывай опыт.\n"
            "🎖 Повышай звание.\n"
            "🏆 Стань лучшим игроком города.\n\n"
            "✅ Соединение с сервером установлено!\n"
            "🔧 Идёт тестирование версии ВКонтакте.",
            keyboard
        )
        return

    # Проверка подключения.

    if text in ("пинг", "/пинг", "ping", "/ping"):
        await send_message(
            session,
            peer_id,
            "🟢 Сервер работает!\n\n"
            "✅ ВКонтакте подключён.\n"
            "✅ Сообщения принимаются.\n"
            "✅ Отправка сообщений работает.",
            keyboard
        )
        return

    # Проверка профиля.

    if text in (
        "профиль",
        "/профиль",
        "📁 профиль"
    ):
        await send_message(
            session,
            peer_id,
            "📁 ЛИЧНОЕ ДЕЛО\n\n"
            f"🆔 Твой VK ID: {user_id}\n"
            f"💬 ID диалога: {peer_id}\n\n"
            "🔧 Игровой профиль пока не подключён.",
            keyboard
        )
        return

    # Проверка работы.

    if text in (
        "работать",
        "/работать",
        "💼 работать"
    ):
        await send_message(
            session,
            peer_id,
            "💼 РАБОТА\n\n"
            "✅ Команда успешно получена.\n"
            "🔧 Система заданий пока не подключена.",
            keyboard
        )
        return

    # Проверка рейтинга.

    if text in (
        "топ",
        "/топ",
        "🏆 топ"
    ):
        await send_message(
            session,
            peer_id,
            "🏆 ТОП ИГРОКОВ\n\n"
            "✅ Команда успешно получена.\n"
            "🔧 Общий рейтинг пока не подключён.",
            keyboard
        )
        return

    # Список команд.

    if text in (
        "помощь",
        "/помощь",
        "команды",
        "📖 помощь"
    ):
        await send_message(
            session,
            peer_id,
            "📖 СПИСОК КОМАНД\n\n"
            "Начать — начало игры\n"
            "Профиль — личное дело\n"
            "Работать — отправиться на задание\n"
            "Топ — рейтинг игроков\n"
            "Пинг — проверка сервера\n"
            "Помощь — список команд\n\n"
            "🔧 Тестовая версия VK-бота.",
            keyboard
        )
        return

    # Не отвечаем на обычную переписку в беседах.

    if not is_chat:
        await send_message(
            session,
            peer_id,
            "Напиши «Начать» или выбери команду "
            "на клавиатуре.",
            keyboard
        )


# ==========================================
# ПОДКЛЮЧЕНИЕ LONG POLL
# ==========================================

async def run_vk_bot():
    if not VK_TOKEN or not VK_GROUP_ID:
        print(
            "❌ VK_TOKEN или VK_GROUP_ID не найдены в .env",
            flush=True
        )
        return

    print("🔄 Подключение к ВКонтакте...", flush=True)

    async with aiohttp.ClientSession() as session:
        while True:
            try:
                server_info = await vk_api(
                    session,
                    "groups.getLongPollServer",
                    group_id=VK_GROUP_ID
                )

                server = server_info["server"]
                key = server_info["key"]
                ts = server_info["ts"]

                print(
                    "✅ VK-бот успешно подключён!",
                    flush=True
                )

                while True:
                    params = {
                        "act": "a_check",
                        "key": key,
                        "ts": ts,
                        "wait": 25
                    }

                    async with session.get(
                        server,
                        params=params,
                        timeout=aiohttp.ClientTimeout(total=40)
                    ) as response:
                        response.raise_for_status()
                        data = await response.json(
                            content_type=None
                        )

                    if "failed" in data:
                        if data["failed"] == 1:
                            ts = data["ts"]
                            continue

                        print(
                            "🔄 Обновление подключения VK...",
                            flush=True
                        )
                        await asyncio.sleep(2)
                        break

                    ts = data["ts"]

                    for event in data.get("updates", []):
                        if event.get("type") != "message_new":
                            continue

                        try:
                            message = event["object"]["message"]

                            await handle_message(
                                session,
                                message
                            )

                        except RuntimeError as error:
                            print(
                                f"❌ Ошибка VK: {error}",
                                flush=True
                            )

                        except Exception as error:
                            print(
                                "❌ Ошибка обработки VK: "
                                f"{type(error).__name__}",
                                flush=True
                            )

            except asyncio.CancelledError:
                raise

            except RuntimeError as error:
                print(
                    f"❌ Ошибка подключения VK: {error}",
                    flush=True
                )
                await asyncio.sleep(10)

            except Exception as error:
                print(
                    "❌ Ошибка соединения VK: "
                    f"{type(error).__name__}",
                    flush=True
                )
                await asyncio.sleep(5)
