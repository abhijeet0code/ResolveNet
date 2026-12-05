from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_profile_role")]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="supabase_uid",
            field=models.UUIDField(blank=True, editable=False, null=True, unique=True),
        ),
    ]
