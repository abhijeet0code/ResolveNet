from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("government", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="governmentverificationrequest",
            name="department_name",
            field=models.CharField(blank=True, max_length=180),
        ),
        migrations.AddField(
            model_name="governmentverificationrequest",
            name="applicant_name",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="governmentverificationrequest",
            name="office_address",
            field=models.CharField(blank=True, max_length=250),
        ),
        migrations.AddField(
            model_name="governmentverificationrequest",
            name="district",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="governmentverificationrequest",
            name="state",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="governmentverificationrequest",
            name="phone",
            field=models.CharField(default="", max_length=20),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="governmentverificationrequest",
            name="department",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="verification_requests",
                to="government.department",
            ),
        ),
    ]
