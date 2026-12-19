from django.apps import AppConfig


class TeamConfig(AppConfig):
    name = 'team'

    def ready(self):
        # Импортируем сигналы, чтобы они зарегистрировались
        import team.signals  # noqa