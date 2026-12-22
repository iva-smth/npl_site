# core/management/commands/rebuild_search_index.py
from django.core.management.base import BaseCommand
from equipment.models import Equipment
from publications.models import Publication
from team.models import Employee


class Command(BaseCommand):
    help = (
        'Перестраивает поисковый индекс (search_text) для всех моделей. '
        'Запускайте после bulk-импорта/обновлений в обход сигналов.'
    )
    
    def handle(self, *args, **options):
        self.stdout.write('Начинаю перестройку поискового индекса...')
        
        # Equipment
        self.stdout.write('Обновляю Equipment...')
        count = 0
        for eq in Equipment.objects.select_related('category', 'direction', 'group').all():
            from equipment.signals import update_equipment_search_text
            update_equipment_search_text(eq)
            count += 1
        self.stdout.write(self.style.SUCCESS(f'Обновлено {count} записей Equipment'))
        
        # Publication
        self.stdout.write('Обновляю Publication...')
        count = 0
        for pub in Publication.objects.select_related('direction').prefetch_related('authors_employees').all():
            from publications.signals import update_publication_search_text
            update_publication_search_text(pub)
            count += 1
        self.stdout.write(self.style.SUCCESS(f'Обновлено {count} записей Publication'))
        
        # Employee
        self.stdout.write('Обновляю Employee...')
        count = 0
        for emp in Employee.objects.select_related('position', 'direction', 'group').all():
            from team.signals import update_employee_search_text
            update_employee_search_text(emp)
            count += 1
        self.stdout.write(self.style.SUCCESS(f'Обновлено {count} записей Employee'))
        
        self.stdout.write(self.style.SUCCESS('Перестройка поискового индекса завершена!'))