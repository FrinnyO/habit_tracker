from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='habits/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('delete/<int:habit_id>/', views.delete_habit, name='delete_habit'),
    path("api/bot/link/", views.bot_link_telegram, name="bot_link_telegram"),
    path("api/bot/due-reminders/", views.bot_due_reminders, name="bot_due_reminders"),
    path("api/bot/mark-reminded/", views.bot_mark_reminded, name="bot_mark_reminded"),
]
