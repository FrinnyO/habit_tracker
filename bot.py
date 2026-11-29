import logging
import os
import time
from dotenv import load_dotenv
import requests

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("habit_bot")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
SITE_URL = os.getenv("SITE_URL", "https://Frinny.pythonanywhere.com").rstrip("/")
BOT_API_SECRET = os.getenv("BOT_API_SECRET", "").strip()

if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в .env")
if not BOT_API_SECRET:
    raise RuntimeError("Не задан BOT_API_SECRET в .env")

TG_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"
BOT_HEADERS = {"X-Bot-Secret": BOT_API_SECRET}


def send_telegram_message(chat_id: str, text: str) -> bool:
    try:
        resp = requests.post(
            f"{TG_API_URL}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            logger.warning("Telegram API вернул ok=false для chat_id=%s: %s", chat_id, data)
            return False
        return True
    except requests.RequestException as exc:
        logger.error("Ошибка отправки сообщения в chat_id=%s: %s", chat_id, exc)
        return False


def handle_update(update: dict) -> None:
    message = update.get("message")
    if not message:
        return

    chat_id = str(message["chat"]["id"])
    text = (message.get("text") or "").strip()

    if not text.startswith("/start"):
        return

    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        send_telegram_message(
            chat_id,
            "Привет! Чтобы привязать аккаунт, нажми кнопку «Привязать Telegram-бота» в личном кабинете на сайте.",
        )
        return

    token = parts[1].strip()
    try:
        resp = requests.post(
            f"{SITE_URL}/api/bot/link/",
            json={"token": token, "chat_id": chat_id},
            headers=BOT_HEADERS,
            timeout=10,
        )
        if resp.status_code == 200 and resp.json().get("ok"):
            username = resp.json().get("username", "аккаунт")
            send_telegram_message(
                chat_id,
                f"✅ Аккаунт «{username}» успешно привязан! Теперь сюда будут приходить напоминания о привычках.",
            )
            logger.info("Привязан аккаунт %s к chat_id=%s", username, chat_id)
        elif resp.status_code == 404:
            send_telegram_message(
                chat_id,
                "❌ Неверный или устаревший токен. Открой личный кабинет на сайте и перейди по кнопке привязки заново.",
            )
        else:
            logger.warning("Ошибка привязки на сайте: status=%s body=%s", resp.status_code, resp.text)
            send_telegram_message(chat_id, "⚠️ Сервер временно не ответил на запрос привязки. Попробуй чуть позже.")
    except requests.RequestException as exc:
        logger.error("Сетевой сбой при обращении к /api/bot/link/: %s", exc)
        send_telegram_message(chat_id, "⚠️ Не удалось связаться с сайтом. Попробуй ещё раз через пару секунд.")


def check_reminders() -> None:
    try:
        resp = requests.get(
            f"{SITE_URL}/api/bot/due-reminders/",
            headers=BOT_HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json()
        if not payload.get("ok"):
            logger.warning("due-reminders вернул ok=false: %s", payload)
            return

        for item in payload.get("reminders", []):
            habit_id = item["habit_id"]
            title = item["title"]
            chat_id = item["chat_id"]

            if send_telegram_message(chat_id, f"⏰ Пора: {title}"):
                mark_resp = requests.post(
                    f"{SITE_URL}/api/bot/mark-reminded/",
                    json={"habit_id": habit_id},
                    headers=BOT_HEADERS,
                    timeout=10,
                )
                if mark_resp.status_code != 200:
                    logger.warning("Не удалось отметить напоминание habit_id=%s: %s", habit_id, mark_resp.status_code)
    except requests.RequestException as exc:
        logger.error("Ошибка при проверке напоминаний через API: %s", exc)


def main() -> None:
    logger.info("Бот запущен (API сайта: %s)", SITE_URL)
    offset = None
    last_reminder_check = 0.0

    while True:
        try:
            params = {"timeout": 10}
            if offset is not None:
                params["offset"] = offset

            resp = requests.get(f"{TG_API_URL}/getUpdates", params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            if data.get("ok"):
                for upd in data.get("result", []):
                    offset = upd["update_id"] + 1
                    try:
                        handle_update(upd)
                    except Exception as exc:
                        logger.exception("Ошибка обработки update_id=%s: %s", upd.get("update_id"), exc)
            else:
                logger.warning("getUpdates вернул ok=false: %s", data)
                time.sleep(3)
        except KeyboardInterrupt:
            logger.info("Бот остановлен пользователем")
            break
        except requests.RequestException as exc:
            logger.error("Сетевая ошибка при getUpdates: %s", exc)
            time.sleep(5)
        except Exception as exc:
            logger.exception("Непредвиденная ошибка в цикле опроса: %s", exc)
            time.sleep(5)

        try:
            current_ts = time.time()
            if current_ts - last_reminder_check >= 15:
                check_reminders()
                last_reminder_check = current_ts
        except KeyboardInterrupt:
            logger.info("Бот остановлен пользователем")
            break
        except Exception as exc:
            logger.exception("Ошибка в блоке напоминаний: %s", exc)

        time.sleep(1)


if __name__ == "__main__":
    main()
