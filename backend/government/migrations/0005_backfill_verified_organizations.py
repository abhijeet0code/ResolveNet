from django.db import migrations
from django.utils import timezone


def backfill_verified_government_organizations(apps, schema_editor):
    Department = apps.get_model("government", "Department")
    DepartmentMembership = apps.get_model("government", "DepartmentMembership")
    Organization = apps.get_model("organizations", "Organization")
    OrganizationMembership = apps.get_model("organizations", "OrganizationMembership")
    db = schema_editor.connection.alias

    for department in Department.objects.using(db).all().iterator():
        if not DepartmentMembership.objects.using(db).filter(department_id=department.pk, is_active=True).exists():
            continue
        organization = department.organization_id
        if organization:
            org = Organization.objects.using(db).filter(pk=organization).first()
        else:
            org = Organization.objects.using(db).create(
                organization_type="government",
                legal_name=department.name,
                display_name=department.name,
                official_website=department.official_website or "",
                address="",
                city=department.city or "",
                state=department.state or "",
                country="India",
                verification_reference=department.slug,
                is_verified=True,
                is_active=department.is_active,
                verified_at=timezone.now(),
            )
            Department.objects.using(db).filter(pk=department.pk).update(organization=org)
        if not org:
            continue
        for membership in DepartmentMembership.objects.using(db).filter(department_id=department.pk, is_active=True).iterator():
            OrganizationMembership.objects.using(db).get_or_create(
                organization_id=org.pk,
                user_id=membership.user_id,
                defaults={
                    "designation": membership.designation,
                    "is_primary_contact": False,
                    "is_active": membership.is_active,
                },
            )


class Migration(migrations.Migration):
    dependencies = [
        ("government", "0004_department_organization"),
        ("organizations", "0002_organization_forms"),
    ]

    operations = [
        migrations.RunPython(
            backfill_verified_government_organizations,
            migrations.RunPython.noop,
        ),
    ]
