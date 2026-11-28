from datetime import timedelta
import uuid
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    telegram_chat_id = models.CharField(max_length=50, blank=True, null=True)
    telegram_auth_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    def __str__(self):
        return f"Профиль {self.user.username}"


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)


class Habit(models.Model):
    class ReminderUnit(models.TextChoices):
        MINUTES = 'minutes', 'минут'
        HOURS = 'hours', 'часов'
        DAYS = 'days', 'дней'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='habits')
    title = models.CharField(max_length=200, verbose_name="Привычка")
    reminder_interval = models.PositiveIntegerField(
        default=60,
        verbose_name="Напоминать каждые"
    )
    reminder_unit = models.CharField(
        max_length=10,
        choices=ReminderUnit.choices,
        default=ReminderUnit.MINUTES,
        verbose_name="Единица времени"
    )
    last_reminded_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    created_at = models.DateTimeField(auto_now_add=True)

    def get_reminder_timedelta(self):
        if self.reminder_unit == self.ReminderUnit.HOURS:
            return timedelta(hours=self.reminder_interval)
        if self.reminder_unit == self.ReminderUnit.DAYS:
            return timedelta(days=self.reminder_interval)
        return timedelta(minutes=self.reminder_interval)

    def __str__(self):
        return f"{self.title} ({self.user.username})"
