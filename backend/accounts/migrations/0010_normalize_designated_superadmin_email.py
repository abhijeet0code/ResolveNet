from django.db import migrations


OLD_EMAIL = "abhieetsingh2305k@gmail.com"
DESIGNATED_EMAIL = "abhijeetsingh2305k@gmail.com"


def correct_designated_admin_email(apps, schema_editor):
    """
    Normalize the legacy admin email only when the destination is unused.

    If another account already owns the destination address, preserve both
    accounts and leave the legacy address unchanged. Never merge accounts or
    overwrite an existing identity.
    """
    User = apps.get_model("auth", "User")
    database = schema_editor.connection.alias

    old_users = User.objects.using(database).filter(
        email__iexact=OLD_EMAIL
    )
    target_users = User.objects.using(database).filter(
        email__iexact=DESIGNATED_EMAIL
    )

    if not old_users.exists():
        return

    if old_users.count() != 1:
        raise RuntimeError(
            "Multiple legacy ResolveNet admin accounts found. "
            "Manual investigation is required."
        )

    # The destination belongs to another account. Keep both identities intact.
    if target_users.exists():
        return

    old_users.update(email=DESIGNATED_EMAIL)


def reverse_correct_designated_admin_email(apps, schema_editor):
    User = apps.get_model("auth", "User")
    database = schema_editor.connection.alias

    target_users = User.objects.using(database).filter(
        email__iexact=DESIGNATED_EMAIL
    )
    old_users = User.objects.using(database).filter(
        email__iexact=OLD_EMAIL
    )

    if target_users.count() == 1 and not old_users.exists():
        target_users.update(email=OLD_EMAIL)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0009_profile_occupation"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(
            correct_designated_admin_email,
            reverse_correct_designated_admin_email,
        ),
    ]
