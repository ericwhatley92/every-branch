from django.core.mail.backends.base import BaseEmailBackend


class DatabaseEmailBackend(BaseEmailBackend):
    """Stores every outgoing message in the database for the local inbox (SPEC §9, §38)."""

    def send_messages(self, email_messages):
        from .models import OutboundEmail

        sent = 0
        for message in email_messages:
            html = ""
            for content, mimetype in getattr(message, "alternatives", []) or []:
                if mimetype == "text/html":
                    html = content
            OutboundEmail.objects.create(
                from_email=message.from_email,
                to=list(message.to),
                cc=list(message.cc),
                bcc=list(message.bcc),
                subject=message.subject,
                body_text=message.body,
                body_html=html,
            )
            sent += 1
        return sent
