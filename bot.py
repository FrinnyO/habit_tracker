import logging
import os
import sys
import time
from dotenv import load_dotenv
import requests
import django

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

sys.path.append(BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "habit_tracker.settings")
django.setup()

from django.utils import timezone
from habits.models import UserProfile, Habit

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger("habit_bot")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
if not BOT_TOKEN:
    raise RuntimeError("Не задан BOT_TOKEN в .env")

API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_message(chat_id: str, text: str) -> bool:
    try:
        resp = requests.post(
            f"{API_URL}/sendMessage",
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
        send_message(
            chat_id,
            "Привет! Чтобы привязать аккаунт, нажми кнопку «Привязать Telegram-бота» в личном кабинете на сайте.",
        )
        return

    token = parts[1].strip()
    profile = UserProfile.objects.select_related("user").filter(telegram_auth_token=token).first()
    if not profile:
        send_message(
            chat_id,
            "❌ Неверный или устаревший токен. Открой личный кабинет на сайте и перейди по кнопке привязки заново.",
        )
        return

    profile.telegram_chat_id = chat_id
    profile.save(update_fields=["telegram_chat_id"])
    send_message(
        chat_id,
        f"✅ Аккаунт «{profile.user.username}» успешно привязан! Теперь сюда будут приходить напоминания о привычках.",
    )
    logger.info("Привязан аккаунт %s к chat_id=%s", profile.user.username, chat_id)


def check_reminders() -> None:
    now = timezone.now()
    habits = (
        Habit.objects.select_related("user", "user__profile")
        .filter(
            is_active=True,
            user__profile__telegram_chat_id__isnull=False,
        )
        .exclude(user__profile__telegram_chat_id="")
    )

    for habit in habits:
        try:
            base_time = habit.last_reminded_at or habit.created_at
            interval = habit.get_reminder_timedelta()
            if now >= base_time + interval:
                chat_id = habit.user.profile.telegram_chat_id
                if send_message(chat_id, f"⏰ Пора: {habit.title}"):
                    habit.last_reminded_at = now
                    habit.save(update_fields=["last_reminded_at"])
        except Exception as exc:
            logger.exception("Ошибка при обработке привычки id=%s: %s", habit.pk, exc)


def main() -> None:
    logger.info("Бот запущен...")
    offset = None
    last_reminder_check = 0.0

    while True:
        try:
            params = {"timeout": 10}
            if offset is not None:
                params["offset"] = offset

            resp = requests.get(f"{API_URL}/getUpdates", params=params, timeout=15)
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
            logger.info("Остановка бота по запросу пользователя...")
            break
        except requests.RequestException as exc:
            logger.error("Сетевая ошибка при getUpdates: %s", exc)
            time.sleep(5)
        except Exception as exc:
            logger.exception("Непредвиденная ошибка в основном цикле: %s", exc)
            time.sleep(5)

        try:
            current_ts = time.time()
            if current_ts - last_reminder_check >= 15:
                check_reminders()
                last_reminder_check = current_ts
        except KeyboardInterrupt:
            logger.info("Остановка бота по запросу пользователя...")
            break
        except Exception as exc:
            logger.exception("Ошибка при проверке напоминаний: %s", exc)

        time.sleep(1)


if __name__ == "__main__":
    main()
