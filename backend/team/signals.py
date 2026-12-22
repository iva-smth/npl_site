# team/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from core.search.normalizer import normalize_text
from .models import Employee, Position


def update_employee_search_text(instance, **kwargs):
    """Обновляет нормализованный search_text при сохранении Employee"""
    parts = [
        instance.full_name or '',
    ]

    if instance.position_id and instance.position:
        parts.append(instance.position.title or '')

    # Добавляем email только если он открыт
    if instance.show_email and instance.email:
        parts.append(instance.email)

    # Добавляем телефон только если он открыт
    if instance.show_phone and instance.phone:
        parts.append(instance.phone)

    # Объединяем и сохраняем
    instance.search_text = normalize_text(' '.join(filter(None, parts)))
    Employee.objects.filter(pk=instance.pk).update(search_text=instance.search_text)


@receiver(post_save, sender=Employee)
def employee_post_save(sender, instance, **kwargs):
    update_employee_search_text(instance, **kwargs)


@receiver(post_save, sender=Position)
def position_post_save(sender, instance, **kwargs):
    employees = Employee.objects.filter(position=instance).select_related('position')
    for employee in employees:
        update_employee_search_text(employee)