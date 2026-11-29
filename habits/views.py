import hmac
import json
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from .models import Habit, UserProfile
from .forms import HabitForm, RegisterForm

TELEGRAM_BOT_USERNAME = "frinnys_habit_bot"


def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect('dashboard')
    else:
        form = RegisterForm()
    return render(request, 'habits/register.html', {'form': form})

@login_required
def dashboard(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        form = HabitForm(request.POST)
        if form.is_valid():
            habit = form.save(commit=False)
            habit.user = request.user
            habit.save()
            return redirect('dashboard')
    else:
        form = HabitForm()

    habits = Habit.objects.filter(user=request.user).order_by('-created_at')
    tg_link = f"https://t.me/{TELEGRAM_BOT_USERNAME}?start={profile.telegram_auth_token}"

    return render(request, 'habits/dashboard.html', {
        'form': form,
        'habits': habits,
        'profile': profile,
        'tg_link': tg_link,
    })


@login_required
def delete_habit(request, habit_id):
    habit = get_object_or_404(Habit, id=habit_id, user=request.user)
    if request.method == 'POST':
        habit.delete()
    return redirect('dashboard')

def _is_bot_authorized(request) -> bool:
    secret = getattr(settings, "BOT_API_SECRET", "")
    provided = request.headers.get("X-Bot-Secret", "")
    if not secret or not provided:
        return False
    return hmac.compare_digest(secret, provided)


@csrf_exempt
@require_POST
def bot_link_telegram(request):
    if not _is_bot_authorized(request):
        return JsonResponse({"ok": False, "error": "unauthorized"}, status=401)

    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"ok": False, "error": "invalid_json"}, status=400)

    token = (data.get("token") or "").strip()
    chat_id = str(data.get("chat_id") or "").strip()
    if not token or not chat_id:
        return JsonResponse({"ok": False, "error": "missing_fields"}, status=400)

    profile = UserProfile.objects.select_related("user").filter(telegram_auth_token=token).first()
    if not profile:
        return JsonResponse({"ok": False, "error": "invalid_token"}, status=404)

    profile.telegram_chat_id = chat_id
    profile.save(update_fields=["telegram_chat_id"])

    return JsonResponse({
        "ok": True,
        "username": profile.user.username,
    })


@require_GET
def bot_due_reminders(request):
    if not _is_bot_authorized(request):
        return JsonResponse({"ok": False, "error": "unauthorized"}, status=401)

    now = timezone.now()
    habits = (
        Habit.objects.select_related("user", "user__profile")
        .filter(
            is_active=True,
            user__profile__telegram_chat_id__isnull=False,
        )
        .exclude(user__profile__telegram_chat_id="")
    )

    due = []
    for habit in habits:
        base_time = habit.last_reminded_at or habit.created_at
        if now >= base_time + habit.get_reminder_timedelta():
            due.append({
                "habit_id": habit.pk,
                "title": habit.title,
                "chat_id": habit.user.profile.telegram_chat_id,
            })

    return JsonResponse({"ok": True, "reminders": due})


@csrf_exempt
@require_POST
def bot_mark_reminded(request):
    if not _is_bot_authorized(request):
        return JsonResponse({"ok": False, "error": "unauthorized"}, status=401)

    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"ok": False, "error": "invalid_json"}, status=400)

    habit_id = data.get("habit_id")
    habit = Habit.objects.filter(pk=habit_id).first()
    if not habit:
        return JsonResponse({"ok": False, "error": "not_found"}, status=404)

    habit.last_reminded_at = timezone.now()
    habit.save(update_fields=["last_reminded_at"])
    return JsonResponse({"ok": True})
