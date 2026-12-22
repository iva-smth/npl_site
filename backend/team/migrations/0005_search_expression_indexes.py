from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('team', '0004_search_text_position'),
    ]

    operations = [
        migrations.RunSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_employee_full_name_upper_trgm
            ON team_employee USING gin ((UPPER(full_name::text)) gin_trgm_ops);
            CREATE INDEX IF NOT EXISTS idx_employee_search_text_upper_trgm
            ON team_employee USING gin ((UPPER(search_text::text)) gin_trgm_ops);
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS idx_employee_full_name_upper_trgm;
            DROP INDEX IF EXISTS idx_employee_search_text_upper_trgm;
            """,
        ),
    ]
