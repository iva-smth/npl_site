# publications/signals.py
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from .models import Publication


def update_publication_search_text(instance, **kwargs):
    """Обновляет search_text при сохранении Publication"""
    parts = [
        instance.title or '',
        instance.abstract or '',
        instance.external_authors or '',
        instance.doi or '',
    ]
    
    # Добавляем направление
    if instance.direction:
        parts.append(instance.direction.title)
    
    # Добавляем имена сотрудников-авторов
    for emp in instance.authors_employees.all():
        parts.append(emp.full_name)
    
    # Объединяем и сохраняем
    instance.search_text = ' '.join(filter(None, parts))
    Publication.objects.filter(pk=instance.pk).update(search_text=instance.search_text)


@receiver(post_save, sender=Publication)
def publication_post_save(sender, instance, **kwargs):
    update_publication_search_text(instance, **kwargs)


@receiver(m2m_changed, sender=Publication.authors_employees.through)
def publication_authors_m2m_changed(sender, instance, action, **kwargs):
    """Обновляет search_text при изменении authors_employees (M2M)"""
    if action in ['post_add', 'post_remove', 'post_clear']:
        update_publication_search_text(instance)