from io import StringIO

import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_check_database_reports_and_round_trips():
    out = StringIO()
    call_command("check_database", stdout=out)
    text = out.getvalue()
    assert "PostgreSQL" in text
    assert "Read/write check passed" in text
