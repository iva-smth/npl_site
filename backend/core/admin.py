# backend/core/admin.py

from django.contrib import admin
from .models import SiteSettings, Keyword

@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ('site_name', 'contact_email', 'email_backend_choice', 'updated_at')
    
    fieldsets = (
        ('Основная информация', {
            'fields': ('site_name', 'logo', 'description')
        }),
        ('Контактная информация', {
            'fields': ('contact_email', 'contact_phone', 'address')
        }),
        ('Социальные сети', {
            'fields': ('social_vk', 'social_telegram')
        }),
        ('Форма обратной связи', {
            'fields': ('feedback_emails',),
            'description': 'Введите email-адреса получателей через запятую'
        }),
        ('Настройки отправки Email', {
            'fields': (
                'email_backend_choice',
                'default_from_email',
                'smtp_host',
                'smtp_port',
                'smtp_use_ssl',
                'smtp_use_tls',
                'smtp_user',
                'smtp_password',
            ),
            'description': 'Настройте SMTP для отправки писем на реальную почту. Для тестирования используйте "В консоль".'
        }),
    )

@admin.register(Keyword)
class KeywordAdmin(admin.ModelAdmin):
    list_display = ('word', 'count')
    ordering = ('-count',)