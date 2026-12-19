# core/search/engine.py
"""
Каскадный движок поиска.
Порядок ступеней:
1. Exact / prefix match (icontains)
2. Варианты раскладки → icontains
3. Поиск по буквенно-цифровому коду (если включено)
4. Multi-word: все слова запроса должны встретиться
5. Fuzzy: триграммное сходство через pg_trgm (НОВАЯ СТУПЕНЬ)

На Этапе 2 добавлена ступень 5 с использованием TrigramWordSimilarity.
"""
from dataclasses import dataclass

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Q, QuerySet, Value

from .config import SearchConfig
from .layout import get_layout_variants
from .normalizer import extract_code_from_query, normalize_text


@dataclass
class SearchResult:
    """Результат поиска с метаданными."""
    queryset: QuerySet
    query: str
    used_query: str | None = None
    match_type: str | None = None  # exact | layout | code | multiword | fuzzy | None
    is_approximate: bool = False


def smart_search(queryset: QuerySet, query: str, config: SearchConfig) -> SearchResult:
    """Каскадный поиск по конфигурации."""
    q = query.strip()
    if not q:
        return SearchResult(queryset=queryset, query=query)

    q_norm = normalize_text(q)

    # === Ступень 1: точное вхождение ===
    qs = _apply_icontains(queryset, config.exact_fields, q_norm)
    if qs.exists():
        return SearchResult(
            queryset=qs,
            query=query,
            used_query=None,
            match_type='exact',
            is_approximate=False,
        )

    # === Ступень 2: варианты раскладки ===
    variants = get_layout_variants(q, max_variants=6)
    layout_variants_to_try = []  # Сохраняем варианты для fuzzy search
    
    for variant in variants:
        if variant == q:
            continue
        v_norm = normalize_text(variant)
        qs = _apply_icontains(queryset, config.exact_fields, v_norm)
        if qs.exists():
            return SearchResult(
                queryset=qs,
                query=query,
                used_query=variant,
                match_type='layout',
                is_approximate=False,
            )
        # Сохраняем вариант для последующего fuzzy search
        layout_variants_to_try.append((variant, v_norm))

    # === Ступень 3: поиск по коду (буквы + цифры) ===
    if config.enable_code_search:
        code = extract_code_from_query(q)
        if code:
            letters, digits = code
            qs = _match_code(queryset, config.code_fields or ['title'], letters, digits)
            if qs.exists():
                return SearchResult(
                    queryset=qs,
                    query=query,
                    used_query=q,
                    match_type='code',
                    is_approximate=True,
                )

    # === Ступень 4: multi-word (все слова должны встретиться) ===
    words = q_norm.split()
    if len(words) > 1:
        qs = _match_all_words(queryset, config.exact_fields[:3], words)
        if qs.exists():
            return SearchResult(
                queryset=qs,
                query=query,
                used_query=q,
                match_type='multiword',
                is_approximate=True,
            )

    # === Ступень 5: fuzzy через pg_trgm ===
    # Сначала пробуем оригинальный запрос
    qs = _fuzzy_search(queryset, q_norm, config, threshold=0.3)
    if qs.exists():
        return SearchResult(
            queryset=qs,
            query=query,
            used_query=None,          # ← ИСПРАВЛЕНО: искали по оригиналу
            match_type='fuzzy',
            is_approximate=True,
        )
    
    # Если не нашли, пробуем варианты раскладки через fuzzy
    for variant, v_norm in layout_variants_to_try:
        qs = _fuzzy_search(queryset, v_norm, config, threshold=0.3)
        if qs.exists():
            return SearchResult(
                queryset=qs,
                query=query,
                used_query=variant,   # ← правильно: искали по конвертированному варианту
                match_type='fuzzy',
                is_approximate=True,
            )

    # Ничего не найдено
    return SearchResult(
        queryset=queryset.none(),
        query=query,
        match_type=None,
    )


def _apply_icontains(queryset: QuerySet, fields: list[str], value: str) -> QuerySet:
    """icontains по списку полей через OR."""
    if not value or not fields:
        return queryset.none()
    q = Q()
    for field_name in fields:
        q |= Q(**{f'{field_name}__icontains': value})
    return queryset.filter(q)


def _match_code(queryset: QuerySet, fields: list[str], letters: str, digits: str) -> QuerySet:
    """
    Поиск по коду: и буквы, и цифры должны встретиться в одном из полей.
    """
    q = Q()
    for field_name in fields:
        q |= Q(**{
            f'{field_name}__icontains': letters,
        }) & Q(**{
            f'{field_name}__icontains': digits,
        })
    code_compact = letters + digits
    for field_name in fields:
        q |= Q(**{f'{field_name}__icontains': code_compact})
    return queryset.filter(q)


def _match_all_words(queryset: QuerySet, fields: list[str], words: list[str]) -> QuerySet:
    """Все слова запроса должны встретиться (AND по словам, OR по полям)."""
    q_combined = Q()
    for word in words:
        if len(word) < 2:
            continue
        q_word = Q()
        for field_name in fields:
            q_word |= Q(**{f'{field_name}__icontains': word})
        q_combined &= q_word
    if not q_combined:
        return queryset.none()
    return queryset.filter(q_combined)


def _fuzzy_search(queryset: QuerySet, query: str, config: SearchConfig, threshold: float = 0.3) -> QuerySet:
    """
    Fuzzy-поиск через pg_trgm (триграммы).
    Использует TrigramWordSimilarity для ранжирования по релевантности.
    """
    if len(query) < 3:  # Триграммы работают только для строк >= 3 символов
        return queryset.none()
    
    # Аннотируем queryset сходством
    qs = queryset.annotate(
        similarity=TrigramWordSimilarity(Value(query), 'search_text')
    ).filter(
        similarity__gte=threshold
    ).order_by('-similarity')  # Сортируем по релевантности
    
    return qs