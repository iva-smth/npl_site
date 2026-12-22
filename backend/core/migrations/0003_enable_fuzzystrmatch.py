from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_add_trigram_extension'),
    ]

    operations = [
        migrations.RunSQL(
            "CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
