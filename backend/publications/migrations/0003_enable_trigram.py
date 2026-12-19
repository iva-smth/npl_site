# backend/publications/migrations/0003_enable_trigram.py
from django.db import migrations

class Migration(migrations.Migration):
    # ✅ ВАЖНО: Отключаем транзакцию для этой миграции, 
    # так как CREATE INDEX CONCURRENTLY требует этого
    atomic = False 

    dependencies = [
        ('publications', '0002_initial'),
    ]

    operations = [
        migrations.RunSQL(
            "CREATE EXTENSION IF NOT EXISTS pg_trgm;",
            reverse_sql="DROP EXTENSION IF EXISTS pg_trgm;"
        ),
        migrations.RunSQL(
            """
            CREATE INDEX CONCURRENTLY idx_publication_title_trgm 
            ON publications_publication USING gin (title gin_trgm_ops);
            """,
            reverse_sql="DROP INDEX IF EXISTS idx_publication_title_trgm;"
        ),
        migrations.RunSQL(
            """
            CREATE INDEX CONCURRENTLY idx_publication_abstract_trgm 
            ON publications_publication USING gin (abstract gin_trgm_ops);
            """,
            reverse_sql="DROP INDEX IF EXISTS idx_publication_abstract_trgm;"
        ),
    ]