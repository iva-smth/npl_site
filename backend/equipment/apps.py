from django.apps import AppConfig


class EquipmentConfig(AppConfig):
    name = 'equipment'

    def ready(self):
        # Импортируем сигналы, чтобы они зарегистрировались
        import equipment.signals  # noqa