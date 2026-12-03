"""Inviting is open to everyone: members' invitations activate straight away (owner decision,
December 2026). Administrators can turn approval back on in Settings."""

from django.db import migrations, models


def open_invitations(apps, schema_editor):
    apps.get_model("membership", "SiteSettings").objects.update(member_invites_need_approval=False)


class Migration(migrations.Migration):
    dependencies = [("membership", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="member_invites_need_approval",
            field=models.BooleanField(
                default=False,
                help_text="When a member invites someone, an administrator or circle steward "
                "approves the new account before it can be used.",
            ),
        ),
        migrations.RunPython(open_invitations, migrations.RunPython.noop),
    ]
