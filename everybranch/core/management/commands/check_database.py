"""Show which database the app is connected to, and prove it can read and write there."""

from django.core.management.base import BaseCommand
from django.db import connection, transaction


class Command(BaseCommand):
    help = "Connect to the configured database, report it, and do a read/write round trip."

    def handle(self, *args, **options):
        settings = connection.settings_dict
        with connection.cursor() as cursor:
            cursor.execute("select version(), current_database(), current_user")
            version, database, user = cursor.fetchone()
        self.stdout.write(f"Host:      {settings['HOST'] or '(local socket)'}")
        self.stdout.write(f"Database:  {database} (user {user})")
        self.stdout.write(f"Server:    {version.split(' on ')[0]}")
        pooled = settings.get("DISABLE_SERVER_SIDE_CURSORS", False)
        self.stdout.write(f"Pooled:    {'yes (server-side cursors off)' if pooled else 'no'}")

        # Write and read back inside a transaction that is always rolled back.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("create temporary table everybranch_check (note text)")
                cursor.execute("insert into everybranch_check values (%s)", ["round trip"])
                cursor.execute("select note from everybranch_check")
                (note,) = cursor.fetchone()
            transaction.set_rollback(True)
        if note != "round trip":
            raise SystemExit("Read/write check failed.")
        self.stdout.write(self.style.SUCCESS("Read/write check passed (nothing was kept)."))
