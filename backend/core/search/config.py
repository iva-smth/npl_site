# core/search/config.py
"""
Конфигурация поиска для каждой сущности.
Определяет, по каким полям искать и какие фичи включать.
"""
from dataclasses import dataclass, field


@dataclass
class SearchConfig:
    """Конфигурация поиска для конкретной сущности."""
    exact_fields: list[str] = field(default_factory=list)
    # Поля-«заголовки»: совпадение в них поднимается наверх при ранжировании
    # (в режиме search_in='all' и при нескольких областях). Также используются
    # как поля для режима search_in='title'.
    title_fields: list[str] = field(default_factory=list)
    # Поля-«описания»: используются в режиме search_in='abstract'.
    body_fields: list[str] = field(default_factory=list)
    # Поля авторов: используются в режиме search_in='authors'.
    author_fields: list[str] = field(default_factory=list)
    # Поля DOI: используются в режиме search_in='doi'.
    doi_fields: list[str] = field(default_factory=list)
    # Поля для typo-поиска (pg_trgm) в режиме search_in='all'.
    # Для конкретных областей используются их собственные поля.
    typo_fields: list[str] = field(default_factory=list)
    typo_threshold: float = 0.3
    typo_min_length: int = 4
    enable_code_search: bool = False
    code_fields: list[str] = field(default_factory=list)
    # Вторичная сортировка после -_title_match (порядок «по году» и т.п.).
    # Пустой кортеж → сортируем только по _title_match.
    secondary_ordering: tuple[str, ...] = ()


EQUIPMENT_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'title',
        'description',
        'specs',
        'doi',
    ],
    title_fields=['title'],
    body_fields=['description', 'specs'],
    doi_fields=['doi'],
    typo_fields=['search_text'],
    secondary_ordering=('title',),
    enable_code_search=True,
    code_fields=['search_text'],
)

PUBLICATION_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'title',
        'abstract',
        'authors_employees__full_name',
        'external_authors',
        'doi',
    ],
    title_fields=['title'],
    body_fields=['abstract'],
    author_fields=['authors_employees__full_name', 'external_authors'],
    doi_fields=['doi'],
    typo_fields=['search_text'],
    secondary_ordering=('-year', '-created_at'),
    enable_code_search=False,
)

EMPLOYEE_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'full_name',
        'position__title',
        'search_text',
    ],
    title_fields=['full_name'],
    typo_fields=['search_text'],
    secondary_ordering=(
        'position__order',
        'direction__order',
        'group__title',
        'full_name',
    ),
    enable_code_search=False,
)
