import shutil
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from everybranch.accounts.models import User
from everybranch.devtools.apps import ALLOWED_ENVIRONMENTS
from seed.datasets import DATASETS


class Command(BaseCommand):
    help = "Load a fictional demonstration dataset (development and test only)."

    def add_arguments(self, parser):
        parser.add_argument("--dataset", default="minimal", choices=sorted(DATASETS))
        parser.add_argument(
            "--reset", action="store_true", help="ERASE ALL DATA before loading the dataset."
        )
        parser.add_argument("--yes", action="store_true", help="Don't ask for confirmation.")

    def handle(self, *args, dataset: str, reset: bool, yes: bool, **options):
        if settings.EVERYBRANCH_ENV not in ALLOWED_ENVIRONMENTS:
            raise CommandError("Demonstration data can only be loaded in development or test.")
        if reset:
            if not yes:
                answer = input("This ERASES ALL DATA in this database. Type RESET to continue: ")
                if answer != "RESET":
                    raise CommandError("Cancelled. Nothing was changed.")
            call_command("flush", interactive=False, verbosity=0)
            # Uploaded files belong to the erased records; remove them too.
            for folder in ("originals", "derived"):
                shutil.rmtree(Path(settings.MEDIA_ROOT) / folder, ignore_errors=True)
        elif User.objects.exists():
            raise CommandError(
                "The database already has accounts. Use `make reset` (--reset) to start over."
            )
        with transaction.atomic():
            DATASETS[dataset]()
        self.stdout.write(self.style.SUCCESS(f"Loaded the “{dataset}” demonstration dataset."))
