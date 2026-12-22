from django.db import migrations


def _normalize(value):
    return ' '.join((value or '').lower().replace('ё', 'е').split())


def backfill_search_text(apps, schema_editor):
    Publication = apps.get_model('publications', 'Publication')
    for publication in Publication.objects.prefetch_related('authors_employees').all():
        parts = [
            publication.title or '',
            publication.abstract or '',
            publication.doi or '',
            publication.external_authors or '',
        ]
        parts.extend(
            employee.full_name or ''
            for employee in publication.authors_employees.all()
        )
        search_text = _normalize(' '.join(part for part in parts if part))
        Publication.objects.filter(pk=publication.pk).update(search_text=search_text)


class Migration(migrations.Migration):

    dependencies = [
        ('publications', '0004_publication_search_text'),
        ('core', '0002_add_trigram_extension'),
    ]

    operations = [
        migrations.RunPython(backfill_search_text, migrations.RunPython.noop),
        migrations.RunSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_publication_search_text_trgm
            ON publications_publication USING gin (search_text gin_trgm_ops);
            """,
            reverse_sql="DROP INDEX IF EXISTS idx_publication_search_text_trgm;",
        ),
    ]
