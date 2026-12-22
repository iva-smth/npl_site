import re

from django.db import migrations


HOMOGLYPH_CYR_TO_LAT = {
    'а': 'a', 'в': 'b', 'е': 'e', 'к': 'k', 'м': 'm',
    'н': 'h', 'о': 'o', 'р': 'p', 'с': 'c', 'т': 't',
    'у': 'y', 'х': 'x',
}
CODE_PATTERN = re.compile(
    r'\b'
    r'([A-Za-zА-Яа-яЁё]{1,10})'
    r'[\s\-]*'
    r'(\d+(?:[.\-]\d+)*)'
    r'\b'
)


def _normalize(value):
    return ' '.join((value or '').lower().replace('ё', 'е').split())


def _normalize_code(value):
    value = _normalize(value)
    value = re.sub(r'[-\s.]+', '', value)
    return ''.join(HOMOGLYPH_CYR_TO_LAT.get(ch, ch) for ch in value)


def _extract_codes(title):
    codes = []
    for letters, digits in CODE_PATTERN.findall(title or ''):
        code = _normalize_code(letters + digits)
        if code and code not in codes:
            codes.append(code)
    return codes


def backfill_search_text(apps, schema_editor):
    Equipment = apps.get_model('equipment', 'Equipment')
    for equipment in Equipment.objects.all():
        parts = [equipment.title or '']
        parts.extend(_extract_codes(equipment.title))
        search_text = _normalize(' '.join(part for part in parts if part))
        Equipment.objects.filter(pk=equipment.pk).update(search_text=search_text)


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0005_equipment_doi'),
        ('core', '0002_add_trigram_extension'),
    ]

    operations = [
        migrations.RunPython(backfill_search_text, migrations.RunPython.noop),
        migrations.RunSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_equipment_search_text_trgm
            ON equipment_equipment USING gin (search_text gin_trgm_ops);
            """,
            reverse_sql="DROP INDEX IF EXISTS idx_equipment_search_text_trgm;",
        ),
    ]
