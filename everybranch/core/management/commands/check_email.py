"""Send one test email through the real SMTP provider (EMAIL_* variables), not the dev outbox."""

import os

from django.core.mail import EmailMessage, get_connection
from django.core.management.base import BaseCommand, CommandError

NEEDED = ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL")


class Command(BaseCommand):
    help = "Send a test email to --to through the SMTP settings production uses."

    def add_arguments(self, parser):
        parser.add_argument("--to", required=True, help="Where to send the test email")

    def handle(self, *args, **options):
        missing = [name for name in NEEDED if not os.environ.get(name)]
        if missing:
            raise CommandError(f"Set these first: {', '.join(missing)}")
        sender = os.environ["DEFAULT_FROM_EMAIL"]
        connection = get_connection(
            "django.core.mail.backends.smtp.EmailBackend",
            host=os.environ["EMAIL_HOST"],
            port=int(os.environ.get("EMAIL_PORT", "587")),
            username=os.environ["EMAIL_HOST_USER"],
            password=os.environ["EMAIL_HOST_PASSWORD"],
            use_tls=os.environ.get("EMAIL_USE_TLS", "true").lower() in ("1", "true", "yes", "on"),
            timeout=20,
        )
        message = EmailMessage(
            subject="EveryBranch email check",
            body=(
                "This is a test from EveryBranch's email check. If it arrived in your inbox "
                "(not spam), invitations and password resets will reach your family too.\n"
            ),
            from_email=sender,
            to=[options["to"]],
            connection=connection,
        )
        self.stdout.write(f"From:      {sender}")
        self.stdout.write(f"Via:       {os.environ['EMAIL_HOST']}")
        try:
            message.send()
        except Exception as exc:
            raise CommandError(f"Sending failed: {exc}") from exc
        self.stdout.write(self.style.SUCCESS(f"Sent to {options['to']}. Check that inbox."))
