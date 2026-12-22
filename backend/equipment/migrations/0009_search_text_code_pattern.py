import re

from django.db import migrations


HOMOGLYPH_CYR_TO_LAT = {
    'а': 'a', 'в': 'b', 'е': 'e', 'к': 'k', 'м': 'm',
    'н': 'h', 'о': 'o', 'р': 'p', 'с': 'c', 'т': 't',
    'у': 'y', 'х': 'x',
}
CODE_PATTERN = re.compile(
    r'\b('
    r'(?:'
    r'[A-Za-zА-Яа-яЁё]{1,10}[.\-]?\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]*'
    r'|[A-ZА-ЯЁ]{1,10}\s+\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]*'
    r'|[A-Za-zА-Яа-яЁё]{1,3}\s+\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]*'
    r'|\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]+'
    r')'
    r')\b'
)


def _normalize(value):
    return ' '.join((value or '').lower().replace('ё', 'е').split())


def _normalize_code(value):
    value = _normalize(value)
    value = re.sub(r'[-\s.]+', '', value)
    return ''.join(HOMOGLYPH_CYR_TO_LAT.get(ch, ch) for ch in value)


def _extract_codes(title):
    codes = []
    for raw_code in CODE_PATTERN.findall(title or ''):
        code = _normalize_code(raw_code)
        if code and code not in codes:
            codes.append(code)
    return codes


def backfill_search_text(apps, schema_editor):
    Equipment = apps.get_model('equipment', 'Equipment')
    for equipment in Equipment.objects.all():
        parts = [
            equipment.title or '',
            equipment.description or '',
            equipment.specs or '',
            equipment.doi or '',
        ]
        parts.extend(_extract_codes(equipment.title))
        search_text = _normalize(' '.join(part for part in parts if part))
        Equipment.objects.filter(pk=equipment.pk).update(search_text=search_text)


class Migration(migrations.Migration):

    dependencies = [
        ('equipment', '0008_search_expression_indexes'),
    ]

    operations = [
        migrations.RunPython(backfill_search_text, migrations.RunPython.noop),
    ]
