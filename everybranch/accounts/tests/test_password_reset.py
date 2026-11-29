import re

import pytest
from django.urls import reverse

from everybranch.audit.models import AuditEvent
from everybranch.outbox.models import OutboundEmail

DB_EMAIL = "everybranch.outbox.backends.DatabaseEmailBackend"


@pytest.fixture(autouse=True)
def capture_email_in_db(settings):
    settings.EMAIL_BACKEND = DB_EMAIL


def reset_link_from_inbox() -> str:
    email = OutboundEmail.objects.get()
    match = re.search(r"http://testserver(/password-reset/[^\s]+/)", email.body_text)
    assert match, email.body_text
    return match.group(1)


def test_password_reset_flow_end_to_end(client, member, password):
    response = client.post(reverse("accounts:password_reset"), {"email": member.email})
    assert response.status_code == 302

    email = OutboundEmail.objects.get()
    assert email.to == [member.email]
    assert email.subject == "Reset your EveryBranch password"

    link = reset_link_from_inbox()
    form_page = client.get(link, follow=True)
    assert b"Choose a new password" in form_page.content
    set_url = form_page.redirect_chain[-1][0]
    new_password = "A-brand-new-password-42"
    done = client.post(set_url, {"new_password1": new_password, "new_password2": new_password})
    assert done.status_code == 302

    member.refresh_from_db()
    assert member.check_password(new_password)
    assert AuditEvent.objects.filter(action="account.password_reset", entity_id=str(member.pk))

    # The link is single-use.
    reused = client.get(link, follow=True)
    assert b"This link no longer works" in reused.content


def test_unknown_email_gets_same_response_and_no_mail(client, db):
    response = client.post(reverse("accounts:password_reset"), {"email": "nobody@example.test"})
    assert response.status_code == 302
    assert not OutboundEmail.objects.exists()


def test_suspended_accounts_receive_no_reset_mail(client, make_user):
    from everybranch.accounts.models import User

    user = make_user(status=User.Status.SUSPENDED)
    client.post(reverse("accounts:password_reset"), {"email": user.email})
    assert not OutboundEmail.objects.exists()
