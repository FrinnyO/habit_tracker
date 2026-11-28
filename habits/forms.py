from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Habit


class HabitForm(forms.ModelForm):
    class Meta:
        model = Habit
        fields = ['title', 'reminder_interval', 'reminder_unit']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Например: Выпить стакан воды'}),
            'reminder_interval': forms.NumberInput(attrs={'min': 1}),
        }


class RegisterForm(UserCreationForm):
    username = forms.CharField(
        label="Имя пользователя",
        help_text="Только буквы, цифры и символы @/./+/-/_.",
    )
    password1 = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput,
        help_text="Минимум 8 символов. Не должен состоять только из цифр или быть слишком простым.",
    )
    password2 = forms.CharField(
        label="Подтверждение пароля",
        widget=forms.PasswordInput,
        help_text="Введите тот же пароль ещё раз для проверки.",
    )

    class Meta:
        model = User
        fields = ("username",)
