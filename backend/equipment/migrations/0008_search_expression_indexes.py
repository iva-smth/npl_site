from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0007_search_text_extended'),
    ]

    operations = [
        migrations.RunSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_equipment_title_upper_trgm
            ON equipment_equipment USING gin ((UPPER(title::text)) gin_trgm_ops);
            CREATE INDEX IF NOT EXISTS idx_equipment_description_upper_trgm
            ON equipment_equipment USING gin ((UPPER(description::text)) gin_trgm_ops);
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_equipment_title_upper_trgm;
            DROP INDEX IF EXISTS idx_equipment_description_upper_trgm;
            """,
        ),
    ]
