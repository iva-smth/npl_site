# core/search/config.py
"""
Конфигурация поиска для каждой сущности.
Определяет, по каким полям искать и какие фичи включать.
"""
from dataclasses import dataclass, field


@dataclass
class SearchConfig:
    """Конфигурация поиска для конкретной сущности."""
    # Поля для точного/prefix поиска (через icontains)
    exact_fields: list[str] = field(default_factory=list)
    # Включить ли отдельную ветку поиска по буквенно-цифровому коду
    enable_code_search: bool = False
    # Поля, в которых ищем код (обычно только title)
    code_fields: list[str] = field(default_factory=list)


EQUIPMENT_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'title',
        'description',
        'category__title',
        'direction__title',
        'group__title',
    ],
    enable_code_search=True,
    code_fields=['title'],
)

PUBLICATION_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'title',
        'abstract',
        'external_authors',
        'authors_employees__full_name',
        'doi',
    ],
    enable_code_search=False,
)

EMPLOYEE_SEARCH_CONFIG = SearchConfig(
    exact_fields=[
        'full_name',
        'position__title',
        'direction__title',
        'group__title',
        'bio',
    ],
    enable_code_search=False,
)