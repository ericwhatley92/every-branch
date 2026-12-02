from django.apps import AppConfig


class ErrorsConfig(AppConfig):
    name = "everybranch.errors"
    verbose_name = "Error log"

    def ready(self):
        from django.core.signals import got_request_exception

        from .capture import on_request_exception

        got_request_exception.connect(on_request_exception, dispatch_uid="everybranch-error-log")
