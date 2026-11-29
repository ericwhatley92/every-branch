from django.apps import AppConfig


class OutboxConfig(AppConfig):
    name = "everybranch.outbox"
    label = "outbox"
    verbose_name = "Local email capture"
