from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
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
            login(request, user)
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
