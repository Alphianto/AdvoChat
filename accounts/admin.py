from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display  = ('username', 'email', 'role', 'is_verified' if hasattr(CustomUser, 'is_verified') else 'is_active')
    list_filter   = ('role',)
    fieldsets     = UserAdmin.fieldsets + (
        ('AdvoChat', {'fields': ('role', 'phone')}),
    )