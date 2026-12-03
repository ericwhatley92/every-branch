"""Project-level guarantees: migrations are complete, production refuses dev configuration."""

import os
import subprocess
import sys
from io import StringIO

import pytest
from django.core.management import call_command

PROD_ENV = {
    "DJANGO_SETTINGS_MODULE": "config.settings.production",
    "SECRET_KEY": "x" * 50,
    "ALLOWED_HOSTS": "everybranch.example",
}


def run_python(code: str, **env) -> subprocess.CompletedProcess:
    full_env = {**os.environ, **env}
    return subprocess.run(
        [sys.executable, "-c", code], env=full_env, capture_output=True, text=True, timeout=60
    )


@pytest.mark.django_db
def test_no_missing_migrations():
    out = StringIO()
    call_command("makemigrations", "--check", "--dry-run", stdout=out)


def test_production_settings_exclude_dev_tools_and_db_email():
    result = run_python(
        "import django; django.setup(); from django.conf import settings as s;"
        "print('devtools' in ' '.join(s.INSTALLED_APPS), s.EMAIL_BACKEND, s.DEBUG,"
        " s.SESSION_COOKIE_SECURE)",
        **PROD_ENV,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == [
        "False",
        "django.core.mail.backends.smtp.EmailBackend",
        "False",
        "True",
    ]


def test_production_refuses_weak_secret_key():
    result = run_python(
        "import django; django.setup()", **{**PROD_ENV, "SECRET_KEY": "dev-only-insecure"}
    )
    assert result.returncode != 0
    assert "SECRET_KEY" in result.stderr


def test_production_has_no_dev_routes_or_seed_command():
    result = run_python(
        "import django; django.setup();"
        "from django.urls import resolve, Resolver404\n"
        "try:\n    resolve('/__dev__/'); print('dev-route')\n"
        "except Resolver404:\n    print('no-dev-route')\n"
        "from django.core.management import get_commands; print('seed' in get_commands())",
        **PROD_ENV,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["no-dev-route", "False"]


def test_production_serves_static_files_without_collectstatic():
    # Vercel never runs collectstatic (vercel.json "builds" ignore the Build Command), so pages
    # must still render and the logo/CSS must still be served from the apps' static folders.
    result = run_python(
        "import django; django.setup()\n"
        "from django.conf import settings as s\n"
        "from django.templatetags.static import static\n"
        "from django.test import Client\n"
        "assert not (s.STATIC_ROOT / 'staticfiles.json').exists(), 'collectstatic has run'\n"
        "url = static('img/everybranch-mark.svg')\n"
        "r = Client().get(url, secure=True, HTTP_HOST='everybranch.example')\n"
        "print(url, r.status_code)",
        **PROD_ENV,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["/static/img/everybranch-mark.svg", "200"]


def test_allowed_hosts_forgive_pasted_urls():
    from config.settings.base import host_names

    assert host_names("https://every-branch.vercel.app/, everybranch.com,") == [
        "every-branch.vercel.app",
        "everybranch.com",
    ]
    assert host_names("localhost,127.0.0.1") == ["localhost", "127.0.0.1"]


def test_no_code_or_templates_in_folders_named_public():
    """Vercel treats folders named "public" as static files and leaves them out of the Python
    app, so templates there are missing on the live site (it broke /history/, /stories/ and
    /kitchen/ once). Keep app code and templates out of such folders."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    found = [
        str(path.relative_to(root))
        for top in ("everybranch", "templates", "config")
        for path in (root / top).rglob("public")
        if path.is_dir()
    ]
    assert found == []


def test_security_txt_says_how_to_report_problems(client):
    response = client.get("/.well-known/security.txt")
    text = response.content.decode()
    assert response.status_code == 200 and response["Content-Type"].startswith("text/plain")
    assert "Contact: mailto:" in text and "Expires: " in text
