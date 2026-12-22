from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('publications', '0005_search_index'),
    ]

    operations = [
        migrations.RunSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_publication_title_upper_trgm
            ON publications_publication USING gin ((UPPER(title::text)) gin_trgm_ops);
            CREATE INDEX IF NOT EXISTS idx_publication_abstract_upper_trgm
            ON publications_publication USING gin ((UPPER(abstract::text)) gin_trgm_ops);
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_publication_title_upper_trgm;
            DROP INDEX IF EXISTS idx_publication_abstract_upper_trgm;
            """,
        ),
    ]
