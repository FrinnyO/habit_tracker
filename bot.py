import os
import sys
import time
import requests
import django

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "habit_tracker.settings")
django.setup()

from django.utils import timezone
from datetime import timedelta
from habits.models import UserProfile, Habit

load_dotenv(BASE_DIR/".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise RuntimeError("Не задан токен бота")
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


def send_message(chat_id, text):
    try:
        requests.post(
            f"{API_URL}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=10,
        )
    except Exception as e:
        print(f"[Ошибка отправки] chat_id={chat_id}: {e}")


def handle_update(update):
    message = update.get("message")
    if not message:
        return

    chat_id = str(message["chat"]["id"])
    text = (message.get("text") or "").strip()

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        if len(parts) == 2:
            token = parts[1].strip()
            profile = UserProfile.objects.filter(telegram_auth_token=token).first()
            if profile:
                profile.telegram_chat_id = chat_id
                profile.save()
                send_message(
                    chat_id,
                    f"✅ Аккаунт «{profile.user.username}» успешно привязан! Теперь сюда будут приходить напоминания о привычках.",
                )
            else:
                send_message(
                    chat_id,
                    "❌ Неверный или устаревший токен. Открой личный кабинет на сайте и перейди по кнопке привязки заново.",
                )
        else:
            send_message(
                chat_id,
                "Привет! Чтобы привязать аккаунт, нажми кнопку «Привязать Telegram-бота» в личном кабинете на сайте.",
            )


def check_reminders():
    now = timezone.now()
    habits = Habit.objects.filter(
        is_active=True,
        user__profile__telegram_chat_id__isnull=False,
    ).exclude(user__profile__telegram_chat_id="")

    for habit in habits:
        next_time = habit.last_reminded_at + habit.get_reminder_timedelta()
        if now >= next_time:
            chat_id = habit.user.profile.telegram_chat_id
            send_message(chat_id, f"⏰ Пора: {habit.title}")
            habit.last_reminded_at = now
            habit.save()

def main():
    print("Бот запущен...")
    offset = None
    last_reminder_check = 0

    while True:
        try:
            params = {"timeout": 10}
            if offset is not None:
                params["offset"] = offset

            resp = requests.get(f"{API_URL}/getUpdates", params=params, timeout=15).json()
            if resp.get("ok"):
                for upd in resp.get("result", []):
                    offset = upd["update_id"] + 1
                    handle_update(upd)
        except Exception as e:
            print(f"[Ошибка getUpdates]: {e}")
            time.sleep(3)

        current_ts = time.time()
        if current_ts - last_reminder_check >= 15:
            check_reminders()
            last_reminder_check = current_ts

        time.sleep(1)


if __name__ == "__main__":
    main()
