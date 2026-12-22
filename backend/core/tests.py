import json
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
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
    _PHYSICAL_KEYS,
    convert_layout,
    generate_alternative_variants,
    get_layout_variants,
    get_symbol_alternatives,
)
from core.search.normalizer import (
    extract_code_from_query,
    extract_codes_from_title,
    extract_normalized_code_from_query,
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

    def test_extract_codes_with_digit_first_and_suffix(self):
        codes = extract_codes_from_title('Датчик 500D и блок ab12cd')
        self.assertIn('500d', codes)
        self.assertIn('ab12cd', codes)

    def test_extract_normalized_code_from_query(self):
        self.assertEqual(extract_normalized_code_from_query('ВК-500'), 'bk500')
        self.assertEqual(extract_normalized_code_from_query('500D'), '500d')
        self.assertEqual(extract_normalized_code_from_query('ab12cd'), 'ab12cd')
        self.assertIsNone(extract_normalized_code_from_query('просто текст'))
        self.assertIsNone(extract_normalized_code_from_query('abc 123 xyz'))
        self.assertIsNone(extract_normalized_code_from_query('10.1000/eq1'))


class LayoutTests(SimpleTestCase):
    def test_same_key_alternatives(self):
        self.assertEqual(set(get_symbol_alternatives('2')), {'@', '"'})
        self.assertEqual(set(get_symbol_alternatives('q')), {'Q', 'й', 'Й'})
        self.assertIn('2', get_symbol_alternatives('"'))
        self.assertIn('@', get_symbol_alternatives('"'))
        self.assertEqual(set(get_symbol_alternatives('!')), {'1'})

    def test_every_physical_key_symbols_are_linked(self):
        for key in _PHYSICAL_KEYS:
            symbols = set(key)
            for symbol in symbols:
                reachable = set(get_symbol_alternatives(symbol)) | {symbol}
                self.assertTrue(symbols.issubset(reachable))

    def test_collision_keys_alternatives(self):
        self.assertEqual(
            set(get_symbol_alternatives(';')),
            {':', 'ж', 'Ж', '4', '$'},
        )
        self.assertEqual(set(get_symbol_alternatives("'")), {'"', 'э', 'Э'})
        self.assertTrue(
            {'?', '.', ',', '\\', '|'}.issubset(get_symbol_alternatives('/'))
        )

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

    def test_layout_variants_mixed_words(self):
        variants = get_layout_variants('ghbdtn vbhf', max_variants=8)
        self.assertIn('привет мира', variants)
        self.assertIn('привет vbhf', variants)

    def test_layout_variants_mixed_script_word(self):
        variants = get_layout_variants('привtn', max_variants=6)
        self.assertIn('привет', variants)

    def test_layout_variants_long_mixed_query(self):
        query = 'привет мир тест дом кот vbhf'
        variants = get_layout_variants(query, max_variants=8)
        self.assertIn('привет мир тест дом кот мира', variants)

    def test_layout_variants_long_query(self):
        query = 'ghbdtn ghbdtn ghbdtn ghbdtn ghbdtn ghbdtn'
        variants = get_layout_variants(query, max_variants=8)
        self.assertEqual(
            variants[0],
            'привет привет привет привет привет привет',
        )
        self.assertLessEqual(len(variants), 8)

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

    def test_publication_short_typo_three_letters(self):
        publication = Publication.objects.create(title='Дом культуры', year=2024)
        result = smart_search(Publication.objects.all(), 'доп', PUBLICATION_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_equipment_short_typo_in_code_token(self):
        equipment = Equipment.objects.create(
            title='Импульсный ускоритель электронов ИУЭ-1',
            description='Описание',
        )
        result = smart_search(Equipment.objects.all(), 'иуж', EQUIPMENT_SEARCH_CONFIG)
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.get().pk, equipment.pk)

    def test_query_with_tab_is_normalized(self):
        publication = Publication.objects.create(title='Привет мир', year=2024)
        result = smart_search(
            Publication.objects.all(),
            'привет\tмир',
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'exact')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_overlong_query_is_truncated(self):
        result = smart_search(
            Publication.objects.all(),
            'a' * 400,
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.query, 'a' * 300)

    def test_rebuild_search_index_after_bulk_create(self):
        Publication.objects.bulk_create(
            [Publication(title='Plasma Bulk', slug='plasma-bulk', year=2024)]
        )
        Equipment.objects.bulk_create(
            [
                Equipment(
                    title='Bulk Equipment',
                    slug='bulk-equipment',
                    description='Bulk description',
                )
            ]
        )
        Employee.objects.bulk_create([Employee(full_name='Bulk Employee')])
        publication = Publication.objects.get(slug='plasma-bulk')
        equipment = Equipment.objects.get(slug='bulk-equipment')
        employee = Employee.objects.get(full_name='Bulk Employee')
        self.assertEqual(publication.search_text, '')
        self.assertEqual(equipment.search_text, '')
        self.assertEqual(employee.search_text, '')

        call_command('rebuild_search_index', stdout=StringIO())
        publication.refresh_from_db()
        equipment.refresh_from_db()
        employee.refresh_from_db()
        self.assertIn('plasma bulk', publication.search_text)
        self.assertIn('bulk equipment', equipment.search_text)
        self.assertIn('bulk employee', employee.search_text)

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

    def test_smart_search_none_queryset_raises(self):
        with self.assertRaises(ValueError):
            smart_search(None, 'query', PUBLICATION_SEARCH_CONFIG)

    def test_empty_query_direct(self):
        Publication.objects.create(title='Alpha', year=2024)
        result = smart_search(Publication.objects.all(), '   ', PUBLICATION_SEARCH_CONFIG)
        self.assertIsNone(result.match_type)
        self.assertEqual(result.search_in, 'all')
        self.assertEqual(result.queryset.count(), 1)

    def test_exact_ranking_title_before_abstract(self):
        abstract_match = Publication.objects.create(
            title='Beta study',
            abstract='alpha effect',
            year=2024,
        )
        title_match = Publication.objects.create(
            title='Alpha study',
            abstract='beta effect',
            year=2024,
        )
        result = smart_search(
            Publication.objects.all(),
            'alpha',
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'exact')
        self.assertEqual(
            list(result.queryset.values_list('pk', flat=True)),
            [title_match.pk, abstract_match.pk],
        )

    def test_rank_by_title_false_preserves_ordering(self):
        newer = Publication.objects.create(title='Alpha New', year=2024)
        older = Publication.objects.create(title='Alpha Old', year=2020)
        result = smart_search(
            Publication.objects.order_by('year'),
            'alpha',
            PUBLICATION_SEARCH_CONFIG,
            rank_by_title=False,
        )
        self.assertEqual(
            list(result.queryset.values_list('pk', flat=True)),
            [older.pk, newer.pk],
        )

    def test_m2m_author_matches_are_distinct(self):
        publication = Publication.objects.create(title='Статья', year=2024)
        first = Employee.objects.create(full_name='Иванов Иван')
        second = Employee.objects.create(full_name='Иванов Пётр')
        publication.authors_employees.add(first, second)
        result = smart_search(
            Publication.objects.all(),
            'иванов',
            PUBLICATION_SEARCH_CONFIG,
            search_in='authors',
        )
        self.assertEqual(result.match_type, 'exact')
        self.assertEqual(result.queryset.count(), 1)
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_four_letter_typo_adaptive_threshold(self):
        publication = Publication.objects.create(title='Тест', year=2024)
        result = smart_search(
            Publication.objects.all(),
            'тесд',
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_duplicate_words_in_typo_query(self):
        publication = Publication.objects.create(title='Привет мир', year=2024)
        result = smart_search(
            Publication.objects.all(),
            'превет превет',
            PUBLICATION_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'fuzzy')
        self.assertEqual(result.queryset.get().pk, publication.pk)

    def test_doi_typo_is_disabled(self):
        Equipment.objects.create(
            title='Прибор',
            description='Описание',
            doi='10.1000/abc123',
        )
        result = smart_search(
            Equipment.objects.all(),
            '10.1000/abc124',
            EQUIPMENT_SEARCH_CONFIG,
            search_in='doi',
        )
        self.assertIsNone(result.match_type)
        self.assertEqual(result.queryset.count(), 0)

    def test_layout_variant_priority_first_wins(self):
        first = Equipment.objects.create(
            title='Привет!',
            description='Описание',
        )
        Equipment.objects.create(
            title='Привет1',
            description='Описание',
        )
        result = smart_search(
            Equipment.objects.all(),
            'ghbdtn!',
            EQUIPMENT_SEARCH_CONFIG,
        )
        self.assertEqual(result.match_type, 'layout')
        self.assertEqual(result.used_query, 'привет!')
        self.assertEqual(
            list(result.queryset.values_list('pk', flat=True)),
            [first.pk],
        )

    def test_publication_m2m_signal_updates_search_text(self):
        publication = Publication.objects.create(title='Статья', year=2024)
        employee = Employee.objects.create(full_name='Иванов Иван')
        publication.authors_employees.add(employee)
        publication.refresh_from_db()
        self.assertIn('иванов', publication.search_text)

        publication.authors_employees.remove(employee)
        publication.refresh_from_db()
        self.assertNotIn('иванов', publication.search_text)

    def test_employee_privacy_contacts_in_search_text(self):
        employee = Employee.objects.create(
            full_name='Иванов Иван',
            email='secret@example.com',
            phone='+79990000000',
            show_email=False,
            show_phone=False,
        )
        self.assertNotIn('secret@example.com', employee.search_text)
        self.assertNotIn('+79990000000', employee.search_text)

        employee.show_email = True
        employee.save()
        employee.refresh_from_db()
        self.assertIn('secret@example.com', employee.search_text)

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

    def test_layout_short_typo_fallback(self):
        equipment = Equipment.objects.create(
            title='Привет дом',
            description='Описание',
        )
        result = smart_search(
            Equipment.objects.all(),
            'ghbdtn lhv',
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


class FixtureDataTests(TestCase):
    def test_all_fixtures_are_valid_json(self):
        fixtures_dir = Path(settings.BASE_DIR) / 'fixtures'
        fixture_paths = sorted(fixtures_dir.glob('*/*.json'))
        self.assertTrue(fixture_paths)
        for path in fixture_paths:
            with self.subTest(fixture=str(path)):
                with open(path, encoding='utf-8') as fixture_file:
                    data = json.load(fixture_file)
                self.assertIsInstance(data, list)

    def test_all_non_empty_fixtures_are_loadable(self):
        fixtures_dir = Path(settings.BASE_DIR) / 'fixtures'
        fixture_files = [
            'research/initial_data.json',
            'team/initial_data.json',
            'equipment/initial_data.json',
            'publications/initial_data.json',
        ]
        for relative_path in fixture_files:
            with self.subTest(fixture=relative_path):
                call_command(
                    'loaddata',
                    str(fixtures_dir / relative_path),
                    verbosity=0,
                )

        self.assertEqual(Publication.objects.count(), 600)
        self.assertEqual(Equipment.objects.count(), 150)
        self.assertEqual(Employee.objects.count(), 80)
        self.assertFalse(Publication.objects.filter(search_text='').exists())
        self.assertFalse(Equipment.objects.filter(search_text='').exists())
        self.assertFalse(Employee.objects.filter(search_text='').exists())


class SearchApiTests(TestCase):
    def setUp(self):
        self.publication = Publication.objects.create(
            title='Alpha Quantum',
            abstract='beta gamma',
            external_authors='Delta Author',
            year=2024,
        )
        self.equipment = Equipment.objects.create(
            title='Microscope BK-500',
            description='optical device',
            specs='magnification 100',
            doi='10.1000/eq1',
        )
        self.employee = Employee.objects.create(full_name='Иванов Иван')

    def test_search_endpoints_return_uniform_response(self):
        cases = [
            ('/api/v1/publications/search/', 'quantum'),
            ('/api/v1/equipment/search/', 'microscope'),
            ('/api/v1/employees/search/', 'иванов'),
        ]
        required_keys = {
            'query',
            'used_query',
            'match_type',
            'is_approximate',
            'search_in',
            'count',
            'next',
            'previous',
            'results',
        }
        for url, query in cases:
            with self.subTest(url=url):
                response = self.client.get(url, {'q': query})
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertTrue(required_keys.issubset(data.keys()))
                self.assertEqual(data['search_in'], 'all')
                self.assertGreaterEqual(data['count'], 1)

    def test_publication_search_in_areas(self):
        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'delta', 'search_in': 'authors'},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['search_in'], 'authors')
        self.assertEqual(data['match_type'], 'exact')
        self.assertEqual(data['count'], 1)

        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'beta', 'search_in': 'abstract'},
        )
        data = response.json()
        self.assertEqual(data['search_in'], 'abstract')
        self.assertEqual(data['match_type'], 'exact')
        self.assertEqual(data['count'], 1)

        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'beta', 'search_in': 'title'},
        )
        data = response.json()
        self.assertEqual(data['search_in'], 'title')
        self.assertIsNone(data['match_type'])
        self.assertEqual(data['count'], 0)

        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'delta', 'search_in': 'unknown'},
        )
        self.assertEqual(response.json()['search_in'], 'all')
        self.assertEqual(response.json()['count'], 1)

        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'delta', 'search_in': 'authors,title'},
        )
        self.assertEqual(response.json()['search_in'], 'title,authors')
        self.assertEqual(response.json()['count'], 1)

    def test_equipment_and_employee_search_in_areas(self):
        response = self.client.get(
            '/api/v1/equipment/search/',
            {'q': '10.1000/eq1', 'search_in': 'doi'},
        )
        self.assertEqual(response.json()['search_in'], 'doi')
        self.assertEqual(response.json()['count'], 1)

        response = self.client.get(
            '/api/v1/equipment/search/',
            {'q': 'magnification', 'search_in': 'abstract'},
        )
        self.assertEqual(response.json()['search_in'], 'abstract')
        self.assertEqual(response.json()['count'], 1)

        response = self.client.get(
            '/api/v1/employees/search/',
            {'q': 'иванов', 'search_in': 'title'},
        )
        self.assertEqual(response.json()['search_in'], 'title')
        self.assertEqual(response.json()['count'], 1)

    def test_publication_search_with_filters(self):
        Publication.objects.create(title='Alpha Old', year=2020)
        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'alpha', 'year_from': 2021},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['id'], self.publication.id)

    def test_publication_search_with_ordering(self):
        old = Publication.objects.create(title='Alpha Old', year=2020)
        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': 'alpha', 'ordering': 'year'},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['count'], 2)
        self.assertEqual(
            [item['id'] for item in data['results']],
            [old.id, self.publication.id],
        )

    def test_publications_default_ordering_is_title_asc(self):
        Publication.objects.create(title='Zeta study', year=2020)
        Publication.objects.create(title='Beta study', year=2024)

        response = self.client.get('/api/v1/publications/')
        self.assertEqual(response.status_code, 200)
        titles = [item['title'] for item in response.json()['results']]
        self.assertEqual(titles, sorted(titles))

        response = self.client.get('/api/v1/publications/search/', {'q': ''})
        self.assertEqual(response.status_code, 200)
        titles = [item['title'] for item in response.json()['results']]
        self.assertEqual(titles, sorted(titles))

    def test_empty_query_and_pagination(self):
        Publication.objects.bulk_create(
            [
                Publication(
                    title=f'Bulk publication {idx}',
                    slug=f'bulk-publication-{idx}',
                    year=2020 + (idx % 5),
                )
                for idx in range(21)
            ]
        )

        response = self.client.get('/api/v1/publications/search/', {'q': ''})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNone(data['match_type'])
        self.assertEqual(data['search_in'], 'all')
        self.assertGreaterEqual(data['count'], 22)
        self.assertEqual(len(data['results']), 15)
        self.assertIsNotNone(data['next'])

        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': '', 'page': 2},
        )
        data = response.json()
        self.assertGreaterEqual(len(data['results']), 2)

    def test_page_size_options(self):
        Publication.objects.bulk_create(
            [
                Publication(
                    title=f'Page size publication {idx:02d}',
                    slug=f'page-size-publication-{idx:02d}',
                    year=2024,
                )
                for idx in range(40)
            ]
        )
        # Всего 41 публикация (setUp + 40)
        for page_size, expected_len in [(15, 15), (30, 30), (45, 41)]:
            with self.subTest(page_size=page_size):
                response = self.client.get(
                    '/api/v1/publications/search/',
                    {'q': '', 'page_size': page_size},
                )
                data = response.json()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(data['results']), expected_len)

        response = self.client.get(
            '/api/v1/publications/search/',
            {'q': '', 'page_size': 20},
        )
        self.assertEqual(len(response.json()['results']), 15)

        response = self.client.get(
            '/api/v1/publications/',
            {'page_size': 30},
        )
        self.assertEqual(len(response.json()['results']), 30)
