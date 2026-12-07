# backend/core/email_backend.py

from django.core.mail.backends.smtp import EmailBackend as SMTPEmailBackend
from django.core.mail.backends.console import EmailBackend as ConsoleEmailBackend
from django.core.mail.backends.base import BaseEmailBackend


class DynamicEmailBackend(BaseEmailBackend):
    """
    Кастомный email backend, который читает настройки из БД (SiteSettings).
    Автоматически переключается между SMTP и console в зависимости от настроек.
    """
    
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self._backend = None
        self._load_backend()
    
    def _load_backend(self):
        """Загружает актуальный backend из настроек сайта"""
        try:
            from core.models import SiteSettings
            settings = SiteSettings.objects.first()
            
            if not settings or settings.email_backend_choice == 'console':
                # Используем console backend
                self._backend = ConsoleEmailBackend(fail_silently=self.fail_silently)
            else:
                # Используем SMTP backend с настройками из БД
                self._backend = SMTPEmailBackend(
                    host=settings.smtp_host or 'localhost',
                    port=settings.smtp_port or 465,
                    username=settings.smtp_user,
                    password=settings.smtp_password,
                    use_ssl=settings.smtp_use_ssl,
                    use_tls=settings.smtp_use_tls,
                    fail_silently=self.fail_silently,
                )
        except Exception:
            # Если БД недоступна или ошибка - fallback на console
            self._backend = ConsoleEmailBackend(fail_silently=self.fail_silently)
    
    def send_messages(self, email_messages):
        """Отправляет сообщения через выбранный backend"""
        if not self._backend:
            self._load_backend()
        return self._backend.send_messages(email_messages)