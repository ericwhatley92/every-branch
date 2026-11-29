"""Bootstrap the first real administrator (any environment, including production)."""

import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from everybranch.accounts.models import User
from everybranch.accounts.services import create_user
from everybranch.policy import Role


class Command(BaseCommand):
    help = "Create an administrator account with Admin, Reviewer, Publisher and Member roles."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--name", required=True, help="Display name")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise CommandError(f"An account for {email} already exists.")
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Password (again): "):
            raise CommandError("Passwords didn't match.")
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        create_user(
            email=email,
            display_name=options["name"],
            password=password,
            roles=[Role.ADMIN, Role.REVIEWER, Role.PUBLISHER, Role.MEMBER],
            reason="Created with the create_admin command",
        )
        self.stdout.write(self.style.SUCCESS(f"Administrator {email} created."))
