from django.core.mail import EmailMultiAlternatives

from everybranch.outbox.models import OutboundEmail


def test_database_backend_stores_text_and_html(db, settings):
    settings.EMAIL_BACKEND = "everybranch.outbox.backends.DatabaseEmailBackend"
    message = EmailMultiAlternatives(
        "Welcome", "Plain body", "from@example.test", ["a@example.test"], cc=["c@example.test"]
    )
    message.attach_alternative("<p>HTML body</p>", "text/html")
    assert message.send() == 1

    stored = OutboundEmail.objects.get()
    assert stored.subject == "Welcome"
    assert stored.to == ["a@example.test"]
    assert stored.cc == ["c@example.test"]
    assert stored.body_text == "Plain body"
    assert stored.body_html == "<p>HTML body</p>"
