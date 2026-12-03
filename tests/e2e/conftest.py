import os

import pytest
from django.core.management import call_command
from django.db import connection

# Playwright's sync API runs an event loop in the test thread; Django's ORM calls from that
# thread are safe here because nothing else is running concurrently in it.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

SNAPSHOT = "e2e_snapshot"  # a schema inside the test database; flush never touches it


def _tables() -> list[str]:
    # Every model's table, many-to-many tables included. Names come from Django's own models,
    # never from input, so building SQL with them below is safe (hence the noqa marks).
    return connection.introspection.django_table_names(only_existing=True)


def _columns(cursor, table: str) -> str:
    cursor.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'public'"
        " AND table_name = %s AND is_generated = 'NEVER' ORDER BY ordinal_position",
        [table],
    )
    return ", ".join(f'"{name}"' for (name,) in cursor.fetchall())


def _take_snapshot():
    with connection.cursor() as cursor:
        cursor.execute(f"DROP SCHEMA IF EXISTS {SNAPSHOT} CASCADE; CREATE SCHEMA {SNAPSHOT}")
        for table in _tables():
            cursor.execute(f'CREATE TABLE {SNAPSHOT}."{table}" AS TABLE public."{table}"')


def _restore_snapshot():
    """Put the seeded family back in well under a second, instead of seeding again (~7 s).
    Triggers and foreign-key checks are paused while the rows go back in (they were valid
    when copied), then every id sequence is moved past the restored rows."""
    from django.apps import apps
    from django.core.management.color import no_style

    with connection.cursor() as cursor:
        tables = _tables()
        cursor.execute("SET session_replication_role = replica")
        try:
            cursor.execute(
                "TRUNCATE " + ", ".join(f'public."{t}"' for t in tables) + " RESTART IDENTITY"
            )
            for table in tables:
                cols = _columns(cursor, table)
                cursor.execute(
                    f'INSERT INTO public."{table}" ({cols})'  # noqa: S608
                    f' SELECT {cols} FROM {SNAPSHOT}."{table}"'
                )
        finally:
            cursor.execute("SET session_replication_role = DEFAULT")
        for sql in connection.ops.sequence_reset_sql(no_style(), apps.get_models()):
            cursor.execute(sql)


_snapshot_taken = False


@pytest.fixture
def seeded_site(live_server, transactional_db, settings):
    """The minimal fictional family on a live test server. Seeded once per run; each later
    test gets an exact copy of that first state back from a snapshot."""
    global _snapshot_taken
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"
    settings.SITE_URL = live_server.url  # links in emails point at the test server

    if _snapshot_taken:
        _restore_snapshot()
    else:
        from everybranch.accounts.models import User

        if not User.objects.filter(email="admin@example.test").exists():
            call_command("seed", dataset="minimal", verbosity=0)
        _take_snapshot()
        _snapshot_taken = True
    return live_server.url
