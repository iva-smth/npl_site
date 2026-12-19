# core/search/__init__.py
from .engine import smart_search, SearchResult
from .config import (
    SearchConfig,
    EQUIPMENT_SEARCH_CONFIG,
    PUBLICATION_SEARCH_CONFIG,
    EMPLOYEE_SEARCH_CONFIG,
)

__all__ = [
    'smart_search',
    'SearchResult',
    'SearchConfig',
    'EQUIPMENT_SEARCH_CONFIG',
    'PUBLICATION_SEARCH_CONFIG',
    'EMPLOYEE_SEARCH_CONFIG',
]