from django.apps import AppConfig


class AuditConfig(AppConfig):
    name = "everybranch.audit"
    label = "audit"
    verbose_name = "Audit history"
