from django.urls import reverse

from everybranch.audit.models import AuditEvent
from everybranch.policy import Role

SETTINGS = reverse("accounts:settings")


def test_anonymous_is_sent_to_sign_in(client, db):
    response = client.get(SETTINGS)
    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:sign_in"))


def test_member_can_rename_themselves(client, member):
    client.force_login(member)
    response = client.post(SETTINGS, {"display_name": "Granny Pearl"})
    assert response.status_code == 302
    member.refresh_from_db()
    assert member.display_name == "Granny Pearl"


def test_settings_page_lists_roles_in_plain_language(client, make_user):
    user = make_user(Role.REVIEWER, Role.MEMBER)
    client.force_login(user)
    content = client.get(SETTINGS).content.decode()
    assert "Genealogy Reviewer" in content
    assert "check suggested changes to the family tree" in content


def test_password_change_is_audited_without_secrets(client, member, password):
    client.force_login(member)
    new = "Another-strong-password-7"
    response = client.post(
        reverse("accounts:password_change"),
        {"old_password": password, "new_password1": new, "new_password2": new},
    )
    assert response.status_code == 302
    event = AuditEvent.objects.get(action="account.password_changed")
    assert new not in str(event.before) + str(event.after) + event.summary
    # Still signed in after changing password.
    assert client.get(SETTINGS).status_code == 200
