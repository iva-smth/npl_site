from django.apps import AppConfig


class PublicationsConfig(AppConfig):
    name = 'publications'

    def ready(self):
        # Импортируем сигналы, чтобы они зарегистрировались
        import publications.signals  # noqa