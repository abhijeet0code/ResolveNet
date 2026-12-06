from django.db import migrations, models


def ensure_occupation_column(apps, schema_editor):
    """
    Add the legacy occupation column only when it is missing.

    Some existing ResolveNet databases already received this field through
    earlier occupation migrations that are no longer part of the current
    migration graph. Keeping this operation idempotent lets both those
    databases and fresh installations reach the same Django migration state.
    """
    Profile = apps.get_model("accounts", "Profile")
    table_name = Profile._meta.db_table
    column_name = "occupation"

    with schema_editor.connection.cursor() as cursor:
        existing_columns = {
            column.name
            for column in schema_editor.connection.introspection.get_table_description(
                cursor, table_name
            )
        }

    if column_name in existing_columns:
        # Preserve the existing column and all profile values. In particular,
        # do not attempt to add or recreate a column that legacy migrations
        # have already installed.
        return

    occupation_field = models.CharField(
        choices=[
            ("citizen", "Citizen"),
            ("student", "Student"),
            ("government_official", "Government Official"),
            ("private_sector", "Private Sector"),
            ("self_employed", "Self-employed"),
            ("other", "Other"),
        ],
        default="citizen",
        max_length=30,
    )
    occupation_field.set_attributes_from_name(column_name)
    schema_editor.add_field(Profile, occupation_field)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0008_revokedjwt"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(
                    ensure_occupation_column,
                    reverse_code=migrations.RunPython.noop,
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="profile",
                    name="occupation",
                    field=models.CharField(
                        choices=[
                            ("citizen", "Citizen"),
                            ("student", "Student"),
                            ("government_official", "Government Official"),
                            ("private_sector", "Private Sector"),
                            ("self_employed", "Self-employed"),
                            ("other", "Other"),
                        ],
                        default="citizen",
                        max_length=30,
                    ),
                ),
            ],
        ),
    ]
