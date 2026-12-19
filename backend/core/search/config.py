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
    # (только в режиме search_in='all'). Также используются как поля для
    # режима search_in='title'.
    title_fields: list[str] = field(default_factory=list)
    # Поля-«описания»: используются в режиме search_in='abstract'.
    body_fields: list[str] = field(default_factory=list)
    # Поля авторов: используются в режиме search_in='authors'.
    author_fields: list[str] = field(default_factory=list)
    # Поля DOI: используются в режиме search_in='doi'.
    doi_fields: list[str] = field(default_factory=list)
    enable_code_search: bool = False
    code_fields: list[str] = field(default_factory=list)
    # Вторичная сортировка после -_title_match (порядок «по году» и т.п.).
    # Пустой кортеж → сортируем только по _title_match.
    secondary_ordering: tuple[str, ...] = ()


EQUIPMENT_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'title',
    ],
    enable_code_search=True,
    code_fields=['title'],
)

PUBLICATION_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'title',
        'abstract',
        'authors_employees__full_name',
        'external_authors',   # ← было пропущено, из-за чего внешние авторы не искались
        'doi',
    ],
    title_fields=['title'],
    body_fields=['abstract'],
    author_fields=['authors_employees__full_name', 'external_authors'],
    doi_fields=['doi'],
    secondary_ordering=('-year', '-created_at'),
    enable_code_search=False,
)

EMPLOYEE_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'full_name',
        'email',
        'phone',
    ],
    enable_code_search=False,
)