# equipment/signals.py
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from core.search.normalizer import extract_codes_from_title, normalize_text
from .models import Equipment


def update_equipment_search_text(instance, **kwargs):
    """Обновляет нормализованный search_text при сохранении Equipment"""
    parts = [
        instance.title or '',
        instance.description or '',
        instance.specs or '',
        instance.doi or '',
    ]

    # Извлекаем буквенно-цифровой код из title
    codes = extract_codes_from_title(instance.title)
    parts.extend(codes)

    # Объединяем и сохраняем
    instance.search_text = normalize_text(' '.join(filter(None, parts)))
    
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