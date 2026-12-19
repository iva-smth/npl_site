# equipment/signals.py
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from .models import Equipment


def update_equipment_search_text(instance, **kwargs):
    """Обновляет search_text при сохранении Equipment"""
    parts = [
        instance.title or '',
        instance.description or '',
    ]
    
    # Добавляем связанные поля
    if instance.category:
        parts.append(instance.category.title)
    if instance.direction:
        parts.append(instance.direction.title)
    if instance.group:
        parts.append(instance.group.title)
    
    # Извлекаем буквенно-цифровой код из title
    from core.search.normalizer import extract_codes_from_title
    codes = extract_codes_from_title(instance.title)
    parts.extend(codes)
    
    # Объединяем и сохраняем
    instance.search_text = ' '.join(filter(None, parts))
    
    # Сохраняем без вызова сигналов (чтобы избежать рекурсии)
    Equipment.objects.filter(pk=instance.pk).update(search_text=instance.search_text)


@receiver(post_save, sender=Equipment)
def equipment_post_save(sender, instance, **kwargs):
    update_equipment_search_text(instance, **kwargs)


@receiver(m2m_changed, sender=Equipment.related_equipment.through)
def equipment_m2m_changed(sender, instance, action, **kwargs):
    """Обновляет search_text при изменении related_equipment (M2M)"""
    if action in ['post_add', 'post_remove', 'post_clear']:
        update_equipment_search_text(instance)