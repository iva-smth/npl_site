from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext

from core.search import (
    EQUIPMENT_SEARCH_CONFIG,
    EMPLOYEE_SEARCH_CONFIG,
    PUBLICATION_SEARCH_CONFIG,
    smart_search,
)
from core.search.layout import (
    convert_layout,
    generate_alternative_variants,
    get_layout_variants,
    get_symbol_alternatives,
)
from core.search.normalizer import (
    extract_code_from_query,
    extract_codes_from_title,
    normalize_text,
)
from equipment.models import Equipment
from publications.models import Publication
from team.models import Employee, Position


class NormalizerTests(SimpleTestCase):
    def test_normalize_text_lower_and_whitespace(self):
        self.assertEqual(
            normalize_text('  Привет\t\tМир\nЁлка  '),
            'привет мир елка',
        )

    def test_extract_codes_from_title(self):
        codes = extract_codes_from_title('Аппарат ВК-500 и ИУЭ-1')
        self.assertIn('bk500', codes)
        self.assertIn('иyэ1', codes)

    def test_extract_code_from_query(self):
        self.assertEqual(extract_code_from_query('ВК-500'), ('bk', '500'))
        self.assertEqual(extract_code_from_query('DPO70000'), ('dpo', '70000'))
        self.assertIsNone(extract_code_from_query('просто текст'))


class LayoutTests(SimpleTestCase):
    def test_same_key_alternatives(self):
        self.assertEqual(set(get_symbol_alternatives('2')), {'@', '"'})
        self.assertEqual(set(get_symbol_alternatives('q')), {'Q', 'й', 'Й'})
        self.assertIn('2', get_symbol_alternatives('"'))
        self.assertIn('@', get_symbol_alternatives('"'))
        self.assertEqual(set(get_symbol_alternatives('!')), {'1'})

    def test_convert_layout(self):
        self.assertEqual(convert_layout('ghbdtn', 'en->ru'), 'привет')
        self.assertEqual(convert_layout('руддщ', 'ru->en'), 'hello')

    def test_layout_variants_whole_word(self):
        variants = get_layout_variants('ghbdtn', max_variants=6)
        self.assertEqual(variants[0], 'привет')

        variants = get_layout_variants('привет', max_variants=6)
        self.assertEqual(variants[0], 'ghbdtn')

    def test_layout_variants_word_with_digits(self):
        variants = get_layout_variants('bkr500', max_variants=6)
        self.assertIn('илк500', variants)

    def test_layout_variants_special_symbol(self):
        variants = get_layout_variants('ghbdtn!', max_variants=6)
        self.assertIn('привет!', variants)
        self.assertIn('ghbdtn1', variants)

    def test_layout_variants_combined_layout_and_shift(self):
        variants = get_layout_variants('GHBDTN!', max_variants=6)
        self.assertIn('привет1', variants)

    def test_layout_variants_deterministic_and_limited(self):
        first = get_layout_variants('ghbdtn! test@2024', max_variants=5)
        second = get_layout_variants('ghbdtn! test@2024', max_variants=5)
        self.assertEqual(first, second)
        self.assertLessEqual(len(first), 5)
        self.assertNotIn('ghbdtn! test@2024', first)

    def test_alternative_variants_do_not_touch_letters(self):
        variants = generate_alternative_variants('test@2024', max_variants=4)
        self.assertIn('test22024', variants)
        self.assertIn('test"2024', variants)
        self.assertFalse(any(v.startswith('T') for v in variants))


class SmartSearchTests(TestCase):
    def test_publication_typo(self):
        Publication.objects.create(title='Привет мир', year=2024)
        result = smart_search(Publication.objects.all(), 'превет', PUBLICATION_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.count(), 1)

    def test_publication_yo_normalization(self):
        publication = Publication.objects.create(title='Алёхин Алексей', year=2024)
        result = smart_search(Publication.objects.all(), 'Алехин', PUBLICATION_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'exact')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_publication_search_in_authors_typo(self):
        employee = Employee.objects.create(full_name='Иванов Иван')
        publication = Publication.objects.create(title='Статья', year=2024)
        publication.authors_employees.add(employee)
        result = smart_search(
            Publication.objects.all(),
            'Иваноф',
            PUBLICATION_SEARCH_CONFIG,
            search_in='authors',
        )
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_publication_multiword_ranked_by_title(self):
        title_match = Publication.objects.create(
            title='Quantum modern optics',
            year=2024,
        )
        other_match = Publication.objects.create(
            title='Optics devices',
            abstract='quantum theory',
            year=2024,
        )
        result = smart_search(
            Publication.objects.all(),
            'quantum optics',
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'multiword')
        self.assertEqual(
            list(result.queryset.values_list('pk', flat=True)),
            [title_match.pk, other_match.pk],
        )

    def test_effective_search_in_reported(self):
        result = smart_search(
            Publication.objects.all(),
            'нет такого запроса',
            PUBLICATION_SEARCH_CONFIG,
            search_in='unknown',
        )
        self.assertEqual(result.search_in, 'all')

        result = smart_search(
            Publication.objects.all(),
            'нет такого запроса',
            PUBLICATION_SEARCH_CONFIG,
            search_in='title,authors',
        )
        self.assertEqual(result.search_in, 'title,authors')

    def test_publication_multiword_with_external_author(self):
        publication = Publication.objects.create(
            title='Квантовая оптика',
            external_authors='Иванов Иван',
            year=2024,
        )
        result = smart_search(
            Publication.objects.all(),
            'квантовая иванов',
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'multiword')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_equipment_code_search(self):
        equipment = Equipment.objects.create(
            title='Микроскоп ВК-500',
            description='Описание',
        )
        result = smart_search(Equipment.objects.all(), 'ВК500', EQUIPMENT_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'code')
        self.assertEqual(result.queryset.get().pk, equipment.pk)

    def test_equipment_layout_search(self):
        equipment = Equipment.objects.create(
            title='Привет',
            description='Описание',
        )
        result = smart_search(Equipment.objects.all(), 'Ghbdtn', EQUIPMENT_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'layout')
        self.assertEqual(result.queryset.get().pk, equipment.pk)

    def test_layout_typo_fallback(self):
        equipment = Equipment.objects.create(
            title='Привет мир',
            description='Описание',
        )
        result = smart_search(
            Equipment.objects.all(),
            'ghbdtn vbhf',
            EQUIPMENT_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertIsNotNone(result.used_query)
        self.assertEqual(result.queryset.get().pk, equipment.pk)

    def test_layout_and_fallback_queries_are_batched(self):
        Equipment.objects.create(title='Совсем другое', description='Описание')
        with CaptureQueriesContext(connection) as queries:
            result = smart_search(
                Equipment.objects.all(),
                'ghbdtn!@',
                EQUIPMENT_SEARCH_CONFIG,
            )
        self.assertIsNone(result.match_type)
        self.assertLessEqual(len(queries), 6)

    def test_equipment_description_search(self):
        equipment = Equipment.objects.create(
            title='Микроскоп',
            description='Оптический прибор для лаборатории',
        )
        result = smart_search(
            Equipment.objects.all(),
            'оптический лаборатории',
            EQUIPMENT_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'multiword')
        self.assertEqual(result.queryset.get().pk, equipment.pk)

    def test_employee_typo(self):
        employee = Employee.objects.create(full_name='Иванов Иван')
        result = smart_search(Employee.objects.all(), 'иваноф', EMPLOYEE_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.get().pk, employee.pk)

    def test_employee_position_search_and_update(self):
        position = Position.objects.create(title='Доцент', order=1)
        employee = Employee.objects.create(full_name='Петров Пётр', position=position)
        result = smart_search(Employee.objects.all(), 'доцент', EMPLOYEE_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'exact')
        self.assertEqual(result.queryset.get().pk, employee.pk)

        position.title = 'Профессор'
        position.save()
        employee.refresh_from_db()
        self.assertIn('профессор', employee.search_text)
