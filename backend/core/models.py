# backend/core/models.py

from django.db import models

class SiteSettings(models.Model):
    """Настройки сайта"""
    site_name = models.CharField("Название сайта", max_length=200, default="НПЛ ИПЭПТ ТПУ")
    logo = models.ImageField("Логотип", upload_to='settings/', blank=True, null=True)
    description = models.TextField("Описание сайта", blank=True)
    contact_email = models.EmailField("Email для связи", blank=True)
    contact_phone = models.CharField("Телефон", max_length=20, blank=True)
    address = models.TextField("Адрес", blank=True)
    social_vk = models.URLField("VK", blank=True)
    social_telegram = models.URLField("Telegram", blank=True)
    
    # Поле для формы обратной связи
    feedback_emails = models.TextField(
        "Emails для формы обратной связи",
        blank=True,
        help_text="Введите email-адреса получателей через запятую"
    )
    
    # SMTP настройки
    email_backend_choice = models.CharField(
        "Метод отправки email",
        max_length=20,
        choices=[
            ('console', 'В консоль (для разработки)'),
            ('smtp', 'SMTP сервер'),
        ],
        default='console'
    )
    smtp_host = models.CharField("SMTP хост", max_length=100, blank=True, help_text="Например: smtp.yandex.ru")
    smtp_port = models.PositiveIntegerField("SMTP порт", default=465, blank=True, null=True)
    smtp_use_ssl = models.BooleanField("Использовать SSL", default=True)
    smtp_use_tls = models.BooleanField("Использовать TLS", default=False)
    smtp_user = models.CharField("SMTP логин", max_length=100, blank=True)
    smtp_password = models.CharField("SMTP пароль", max_length=200, blank=True)
    default_from_email = models.EmailField("Email отправителя по умолчанию", default='noreply@npl-tpu.ru')
    
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)

    class Meta:
        verbose_name = "Настройки сайта"
        verbose_name_plural = "Настройки сайта"

    def __str__(self):
        return self.site_name

    def get_feedback_email_list(self):
        """Получить список email для обратной связи"""
        if not self.feedback_emails:
            return []
        return [email.strip() for email in self.feedback_emails.split(',') if email.strip()]


class Keyword(models.Model):
    """Ключевые слова для облака тегов"""
    word = models.CharField("Слово", max_length=100, unique=True)
    count = models.PositiveIntegerField("Частота", default=1)

    class Meta:
        verbose_name = "Ключевое слово"
        verbose_name_plural = "Ключевые слова"
        ordering = ['-count']

    def __str__(self):
        return f"{self.word} ({self.count})"