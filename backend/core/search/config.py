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
    enable_code_search: bool = False
    code_fields: list[str] = field(default_factory=list)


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
        'doi',
    ],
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