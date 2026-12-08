from importlib import import_module

from django.apps import AppConfig


class TransactionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "transaction"

    def ready(self):
        import_module(".signals", self.name)
