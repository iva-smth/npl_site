from django.db import migrations


def _normalize(value):
    return ' '.join((value or '').lower().replace('ё', 'е').split())


def backfill_search_text(apps, schema_editor):
    Employee = apps.get_model('team', 'Employee')
    for employee in Employee.objects.select_related('position').all():
        parts = [employee.full_name or '']
        if employee.position_id and employee.position:
            parts.append(employee.position.title or '')
        if employee.show_email and employee.email:
            parts.append(employee.email)
        if employee.show_phone and employee.phone:
            parts.append(employee.phone)
        search_text = _normalize(' '.join(part for part in parts if part))
        Employee.objects.filter(pk=employee.pk).update(search_text=search_text)


class Migration(migrations.Migration):

    dependencies = [
        ('team', '0003_search_index'),
    ]

    operations = [
        migrations.RunPython(backfill_search_text, migrations.RunPython.noop),
    ]
