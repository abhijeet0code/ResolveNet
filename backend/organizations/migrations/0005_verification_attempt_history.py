from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0004_form_department_scope"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="organizationverificationrequest",
            name="one_pending_org_request_per_user",
        ),
        migrations.AddIndex(
            model_name="organizationverificationrequest",
            index=models.Index(fields=["applicant", "created_at"], name="org_req_applicant_created_idx"),
        ),
    ]
