from django.urls import path
from . import views

urlpatterns = [
    path('',     views.chat_page, name='chat_page'),
    path('api/', views.chat_api,  name='chat_api'),
]


# ─────────────────────────────────────────────────
# chat/admin.py
# ─────────────────────────────────────────────────
# (paste this into chat/admin.py — separate file)
from django.contrib import admin
from .models import ChatHistory

@admin.register(ChatHistory)
class ChatHistoryAdmin(admin.ModelAdmin):
    list_display  = ('user', 'intent', 'emotion', 'confidence', 'is_flagged', 'created_at')
    list_filter   = ('intent', 'emotion', 'is_flagged')
    search_fields = ('user__username', 'user_message', 'bot_response')
    readonly_fields = ('user', 'user_message', 'bot_response', 'intent', 'emotion', 'confidence', 'created_at')
    list_editable  = ('is_flagged',)
    date_hierarchy = 'created_at'
