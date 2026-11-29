from django.db import migrations, models


def assign_existing(apps, schema_editor):
    from everybranch.accounts.usernames import assign_username

    User = apps.get_model("accounts", "User")
    taken = set()
    for user in User.objects.order_by("date_joined"):
        user.username = assign_username(user.display_name, taken.__contains__)
        taken.add(user.username)
        user.save(update_fields=["username"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="username",
            field=models.CharField(editable=False, max_length=150, null=True),
        ),
        migrations.RunPython(assign_existing, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="username",
            field=models.CharField(editable=False, max_length=150, unique=True),
        ),
    ]
