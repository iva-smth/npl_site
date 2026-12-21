# core/search/engine.py
"""
Каскадный движок поиска.
Порядок ступеней:
1. Exact / prefix match (icontains)
2. Варианты раскладки → icontains
3. Поиск по буквенно-цифровому коду (если включено)
4. Multi-word: все слова запроса должны встретиться
5. Fuzzy: триграммное сходство через pg_trgm

Режимы области поиска (search_in):
- 'all'      — по всем exact_fields (title + abstract + авторы + doi),
               с ранжированием: совпадение в title_fields → приоритет.
- 'title'    — только по title_fields.
- 'abstract' — только по body_fields.
"""
from dataclasses import dataclass

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Case, IntegerField, Q, QuerySet, Value, When

from .config import SearchConfig
from .layout import get_layout_variants
from .normalizer import extract_code_from_query, normalize_text


@dataclass
class SearchResult:
    """Результат поиска с метаданными."""
    queryset: QuerySet
    query: str
    used_query: str | None = None
    match_type: str | None = None
    is_approximate: bool = False


VALID_SEARCH_AREAS = ('title', 'abstract', 'authors', 'doi')


def _parse_search_in(search_in: str, config: SearchConfig) -> set[str]:
    """Парсит search_in в набор активных режимов.

    Возвращает подмножество {'all', 'title', 'abstract', 'authors', 'doi'}.
    Всегда непустое: если ничего валидного не передано — {'all'}.
    Область принимается только если для неё в config есть поля.
    """
    if not search_in or search_in == 'all':
        return {'all'}

    parts = {p.strip() for p in search_in.split(',') if p.strip()}
    if 'all' in parts:
        return {'all'}

    valid: set[str] = set()
    for p in parts:
        if p == 'title' and config.title_fields:
            valid.add(p)
        elif p == 'abstract' and config.body_fields:
            valid.add(p)
        elif p == 'authors' and config.author_fields:
            valid.add(p)
        elif p == 'doi' and config.doi_fields:
            valid.add(p)

    return valid if valid else {'all'}


def _get_active_fields(modes: set[str], config: SearchConfig) -> list[str]:
    """Объединение полей всех активных режимов (без дубликатов)."""
    if 'all' in modes:
        return config.exact_fields

    fields: list[str] = []
    if 'title' in modes:
        fields.extend(config.title_fields)
    if 'abstract' in modes:
        fields.extend(config.body_fields)
    if 'authors' in modes:
        fields.extend(config.author_fields)
    if 'doi' in modes:
        fields.extend(config.doi_fields)

    seen: set[str] = set()
    result: list[str] = []
    for f in fields:
        if f not in seen:
            seen.add(f)
            result.append(f)
    return result


def _should_rank_by_title(modes: set[str], rank_by_title: bool) -> bool:
    """Ранжировать по _title_match, только если это осмысленно."""
    if not rank_by_title:
        return False
    if 'all' in modes:
        return True
    # Ранжируем, если title входит в набор и есть ещё хотя бы одна область
    return 'title' in modes and len(modes) > 1


def _get_fuzzy_field(modes: set[str], config: SearchConfig) -> str | None:
    """Поле для fuzzy-ступени. None — fuzzy отключён.

    Приоритет: all → search_text, title → title_fields[0],
    abstract → body_fields[0]. Если только authors/doi — fuzzy
    отключён: триграммы на идентификаторах дают ложные совпадения.
    """
    if 'all' in modes:
        return 'search_text'
    if 'title' in modes:
        return config.title_fields[0] if config.title_fields else None
    if 'abstract' in modes:
        return config.body_fields[0] if config.body_fields else None
    if 'author' in modes:
        return config.author_fields[0] if config.author_fields else None
    if 'doi' in modes:
        return config.doi_fields[0] if config.doi_fields else None
    return None


def smart_search(
    queryset: QuerySet,
    query: str,
    config: SearchConfig,
    search_in: str = 'all',
    rank_by_title: bool = True,
) -> SearchResult:
    """Каскадный поиск по конфигурации.

    search_in — строка с областями поиска через запятую или 'all':
        'all'                  → все поля (exact_fields)
        'title'                → только title_fields
        'title,authors'        → объединение title_fields + author_fields
        'authors,doi'          → только авторы и DOI
    Невалидные значения и пустая строка трактуются как 'all'.

    rank_by_title — только когда выбрано больше одной области и среди
        них есть 'title' (или 'all'). Если True — совпадения в title
        поднимаются наверх (order_by: -_title_match, затем
        config.secondary_ordering).
    """
    if queryset is None:
        raise ValueError('smart_search: queryset must not be None')

    q = query.strip()
    if not q:
        return SearchResult(queryset=queryset.distinct(), query=query)

    modes = _parse_search_in(search_in, config)
    active_fields = _get_active_fields(modes, config)
    rank_fields = (
        config.title_fields if _should_rank_by_title(modes, rank_by_title) else []
    )

    q_norm = normalize_text(q)

    # === Ступень 1: точное вхождение ===
    qs = _apply_icontains_ranked(
        queryset, active_fields, rank_fields, q_norm, config.secondary_ordering
    )
    if qs.exists():
        return SearchResult(
            queryset=qs.distinct(),
            query=query,
            used_query=None,
            match_type='exact',
            is_approximate=False,
        )

    # === Ступень 2: варианты раскладки ===
    variants = get_layout_variants(q, max_variants=6)
    layout_variants_to_try = []
    for variant in variants:
        if variant == q:
            continue
        v_norm = normalize_text(variant)
        qs = _apply_icontains_ranked(
            queryset, active_fields, rank_fields, v_norm, config.secondary_ordering
        )
        if qs.exists():
            return SearchResult(
                queryset=qs.distinct(),
                query=query,
                used_query=variant,
                match_type='layout',
                is_approximate=False,
            )
        layout_variants_to_try.append((variant, v_norm))

    # === Ступень 3: поиск по коду ===
    if config.enable_code_search:
        code = extract_code_from_query(q)
        if code:
            letters, digits = code
            code_fields = _resolve_code_fields(config, search_in)
            qs = _match_code(queryset, code_fields, letters, digits)
            if qs.exists():
                return SearchResult(
                    queryset=qs.distinct(),
                    query=query,
                    used_query=q,
                    match_type='code',
                    is_approximate=True,
                )

    # === Ступень 4: multi-word ===
    words = q_norm.split()
    if len(words) > 1:
        multiword_fields = active_fields[:3] if 'all' in modes else active_fields
        qs = _match_all_words(queryset, multiword_fields, words)
        if qs.exists():
            return SearchResult(
                queryset=qs.distinct(),
                query=query,
                used_query=q,
                match_type='multiword',
                is_approximate=True,
            )

    # === Ступень 5: fuzzy через pg_trgm ===
    # Поле для fuzzy определяется режимом.
    fuzzy_field = _get_fuzzy_field(modes, config)
    if fuzzy_field is not None:
        qs = _fuzzy_search(queryset, q_norm, fuzzy_field, threshold=0.3)
        if qs.exists():
            return SearchResult(
                queryset=qs.distinct(),
                query=query,
                used_query=None,
                match_type='fuzzy',
                is_approximate=True,
            )

        for variant, v_norm in layout_variants_to_try:
            qs = _fuzzy_search(queryset, v_norm, fuzzy_field, threshold=0.3)
            if qs.exists():
                return SearchResult(
                    queryset=qs.distinct(),
                    query=query,
                    used_query=variant,
                    match_type='fuzzy',
                    is_approximate=True,
                )

    # Ничего не найдено
    return SearchResult(
        queryset=queryset.none(),
        query=query,
        match_type=None,
    )


def _resolve_code_fields(config: SearchConfig, search_in: str) -> list[str]:
    """Поля для ступени 'code' с учётом search_in."""
    if search_in == 'title' and config.title_fields:
        return config.title_fields
    if search_in == 'abstract' and config.body_fields:
        return config.body_fields
    return config.code_fields or ['title']


def _apply_icontains_ranked(
    queryset: QuerySet,
    fields: list[str],
    title_fields: list[str],
    value: str,
    secondary_ordering: tuple[str, ...] = (),
) -> QuerySet:
    """icontains по списку полей через OR + опциональное ранжирование.

    Если title_fields непусто — аннотирует _title_match (1 = совпадение
    в одном из title_fields, 0 = нет) и сортирует: сначала по _title_match
    desc, затем по secondary_ordering (годы/даты из конфига).
    Если title_fields пусто — просто filter без сортировки (порядок из
    queryset сохраняется).
    """
    if not value or not fields:
        return queryset.none()

    q = Q()
    for field_name in fields:
        q |= Q(**{f'{field_name}__icontains': value})
    qs = queryset.filter(q)

    if title_fields:
        whens = [
            When(**{f'{f}__icontains': value}, then=Value(1))
            for f in title_fields
        ]
        qs = (
            qs.annotate(
                _title_match=Case(*whens, default=Value(0), output_field=IntegerField())
            )
            .order_by('-_title_match', *secondary_ordering)
        )

    return qs


def _match_code(queryset: QuerySet, fields: list[str], letters: str, digits: str) -> QuerySet:
    """Поиск по коду: и буквы, и цифры должны встретиться в одном из полей."""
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


def _fuzzy_search(
    queryset: QuerySet,
    query: str,
    similarity_field: str | None,
    threshold: float = 0.3,
) -> QuerySet:
    """
    Fuzzy-поиск через pg_trgm по одному полю.
    """
    if similarity_field is None:
        return queryset.none()
    
    if len(query) < 4:
        return queryset.none()
        
    return (
        queryset
        .annotate(similarity=TrigramWordSimilarity(Value(query), similarity_field))
        .filter(similarity__gte=threshold)
        .order_by('-similarity')
    )