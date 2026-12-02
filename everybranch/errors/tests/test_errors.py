"""Error capture: reports are made, carry no private data, and only administrators see them."""

from datetime import timedelta

import pytest
from django.http import HttpResponse
from django.test import Client
from django.urls import include, path, reverse
from django.utils import timezone

from everybranch.errors.capture import record, scrub
from everybranch.errors.models import ErrorReport
from everybranch.policy import Role

SECRET_WORDS = "hunter2-family-secret"


def boom(request):
    secret = request.POST.get("password", "")  # noqa: F841 — a local the report must not keep
    raise RuntimeError("Something broke for priya@example.test")


def fine(request):
    return HttpResponse("ok")


urlpatterns = [
    path("boom/", boom),
    path("fine/", fine),
    path("", include("config.urls")),
]
handler500 = "everybranch.errors.views.server_error"


@pytest.fixture
def crashing_site(settings):
    settings.ROOT_URLCONF = __name__
    return Client(raise_request_exception=False)


@pytest.mark.django_db
def test_a_crash_is_recorded_and_the_page_shows_its_code(crashing_site):
    response = crashing_site.post(
        "/boom/?name=Hannah", {"password": SECRET_WORDS}, HTTP_COOKIE="sessionid=abc123"
    )
    assert response.status_code == 500
    report = ErrorReport.objects.get()
    assert report.code in response.content.decode()
    assert report.error_type == "RuntimeError"
    assert report.method == "POST" and report.path == "/boom/"  # no query string
    assert report.frames and report.frames[-1]["function"] == "boom"
    assert report.frames[-1]["file"] == "everybranch/errors/tests/test_errors.py"


@pytest.mark.django_db
def test_reports_hold_no_form_data_cookies_or_emails(crashing_site):
    crashing_site.post("/boom/?name=Hannah", {"password": SECRET_WORDS}, HTTP_COOKIE="s=abc123")
    report = ErrorReport.objects.get()
    stored = " ".join(
        str(v) for v in (report.message, report.frames, report.path, report.context, report.view)
    )
    for private in (SECRET_WORDS, "abc123", "Hannah", "priya@example.test"):
        assert private not in stored
    assert "[email]" in report.message


@pytest.mark.django_db
def test_signed_in_people_are_identified_by_account_id_only(crashing_site, make_user):
    user = make_user(Role.MEMBER, name="Priya Lindqvist")
    crashing_site.force_login(user)
    crashing_site.get("/boom/")
    report = ErrorReport.objects.get()
    assert report.user_id == str(user.pk)
    assert "Priya" not in str(report.__dict__)


@pytest.mark.django_db
def test_normal_pages_make_no_reports(crashing_site):
    assert crashing_site.get("/fine/").status_code == 200
    assert crashing_site.get("/no-such-page/").status_code == 404
    assert not ErrorReport.objects.exists()


@pytest.mark.django_db
def test_repeats_are_grouped_and_old_reports_expire():
    def fail():
        raise ValueError("same bug")

    codes = []
    for _ in range(2):
        try:
            fail()
        except ValueError as exc:
            codes.append(record(exc, source="worker", context={"job": "1"}))
    first, second = ErrorReport.objects.filter(code__in=codes)
    assert first.fingerprint == second.fingerprint and first.code != second.code
    ErrorReport.objects.filter(code=codes[0]).update(
        occurred_at=timezone.now() - timedelta(days=91)
    )
    try:
        fail()
    except ValueError as exc:
        record(exc)
    assert not ErrorReport.objects.filter(code=codes[0]).exists()


def test_scrub_blanks_emails_and_trims():
    assert scrub("dup key (email)=(a.b+c@mail.example.org)") == "dup key (email)=([email])"
    assert len(scrub("x" * 5000)) == 1000


@pytest.mark.django_db
def test_failed_print_jobs_are_recorded(monkeypatch, family, user):
    from everybranch.printing import worker
    from everybranch.printing.models import JobKind, PrintJob

    def broken(job):
        raise OSError("disk full")

    monkeypatch.setattr(worker, "render", broken)
    job = PrintJob.objects.create(
        kind=JobKind.PEDIGREE, requested_by=user("admin@example.test"), status="running"
    )
    worker.process(job)
    report = ErrorReport.objects.get(source=ErrorReport.Source.WORKER)
    assert report.context == {"job": str(job.pk), "kind": JobKind.PEDIGREE}


@pytest.mark.django_db
def test_only_administrators_see_the_log(client, make_user):
    try:
        raise KeyError("x")
    except KeyError as exc:
        code = record(exc)
    log_url = reverse("errors:log")
    client.force_login(make_user(Role.MEMBER))
    assert client.get(log_url).status_code == 403
    client.force_login(make_user(Role.ADMIN))
    page = client.get(log_url).content.decode()
    assert code in page
    assert client.get(log_url, {"code": code.replace("-", "").lower()}).status_code == 302
    detail = client.get(reverse("errors:detail", args=[code]))
    assert detail.status_code == 200 and "KeyError" in detail.content.decode()


@pytest.mark.django_db
def test_marking_fixed_hides_a_problem_until_it_happens_again(client, make_user):
    def fail():
        raise LookupError("again")

    try:
        fail()
    except LookupError as exc:
        code = record(exc)
    client.force_login(make_user(Role.ADMIN))
    client.post(reverse("errors:resolve", args=[code]))
    assert code not in client.get(reverse("errors:log")).content.decode()
    try:
        fail()
    except LookupError as exc:
        again = record(exc)
    assert again in client.get(reverse("errors:log")).content.decode()


def test_reporting_never_raises_even_without_a_database():
    # No django_db mark: any database use raises, as it would if the database were down.
    try:
        raise RuntimeError("db down")
    except RuntimeError as exc:
        assert len(record(exc)) == 9
