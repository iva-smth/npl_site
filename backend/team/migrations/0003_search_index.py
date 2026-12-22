from django.db import migrations


def _normalize(value):
    return ' '.join((value or '').lower().replace('ё', 'е').split())


def backfill_search_text(apps, schema_editor):
    Employee = apps.get_model('team', 'Employee')
    for employee in Employee.objects.all():
        parts = [employee.full_name or '']
        if employee.show_email and employee.email:
            parts.append(employee.email)
        if employee.show_phone and employee.phone:
            parts.append(employee.phone)
        search_text = _normalize(' '.join(part for part in parts if part))
        Employee.objects.filter(pk=employee.pk).update(search_text=search_text)


class Migration(migrations.Migration):

    dependencies = [
        ('team', '0002_employee_search_text'),
        ('core', '0002_add_trigram_extension'),
    ]

    operations = [
        migrations.RunPython(backfill_search_text, migrations.RunPython.noop),
        migrations.RunSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_employee_search_text_trgm
            ON team_employee USING gin (search_text gin_trgm_ops);
            """,
            reverse_sql="DROP INDEX IF EXISTS idx_employee_search_text_trgm;",
        ),
    ]
