from django.db import migrations


OLD_EMAIL = "abhieetsingh2305k@gmail.com"
DESIGNATED_EMAIL = "abhijeetsingh2305k@gmail.com"


def correct_designated_admin_email(apps, schema_editor):
    """
    Correct the one existing admin address previously recorded with a typo.
    Fail loudly if the target address is already occupied rather than merging
    or changing the wrong account.
    """
    User = apps.get_model("auth", "User")
    old_users = User.objects.using(schema_editor.connection.alias).filter(
        email__iexact=OLD_EMAIL
    )
    target_users = User.objects.using(schema_editor.connection.alias).filter(
        email__iexact=DESIGNATED_EMAIL
    )

    if not old_users.exists():
        return
    if old_users.count() != 1 or target_users.exists():
        raise RuntimeError(
            "Cannot safely normalize the designated ResolveNet Super Admin email. "
            "Inspect the matching auth.User records and resolve duplicate addresses manually."
        )

    old_users.update(email=DESIGNATED_EMAIL)


def reverse_correct_designated_admin_email(apps, schema_editor):
    User = apps.get_model("auth", "User")
    target_users = User.objects.using(schema_editor.connection.alias).filter(
        email__iexact=DESIGNATED_EMAIL
    )
    if target_users.count() == 1 and not User.objects.using(
        schema_editor.connection.alias
    ).filter(email__iexact=OLD_EMAIL).exists():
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
