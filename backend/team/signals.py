# team/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Employee


def update_employee_search_text(instance, **kwargs):
    """Обновляет search_text при сохранении Employee"""
    parts = [
        instance.full_name or '',
        instance.bio or '',
    ]
    
    # Добавляем связанные поля
    if instance.position:
        parts.append(instance.position.title)
    if instance.direction:
        parts.append(instance.direction.title)
    if instance.group:
        parts.append(instance.group.title)
    
    # Объединяем и сохраняем
    instance.search_text = ' '.join(filter(None, parts))
    Employee.objects.filter(pk=instance.pk).update(search_text=instance.search_text)


@receiver(post_save, sender=Employee)
def employee_post_save(sender, instance, **kwargs):
    update_employee_search_text(instance, **kwargs)