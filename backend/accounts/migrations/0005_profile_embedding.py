
import pgvector.django.vector
from pgvector.django import VectorExtension
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0004_profile_avatar_path'),
    ]

    operations = [

        VectorExtension(),

        migrations.AddField(
            model_name='profile',
            name='embedding',
            field=pgvector.django.vector.VectorField(
                blank=True,
                dimensions=384,
                null=True
            ),
        ),
    ]
