# core/search/engine.py
"""
Каскадный движок поиска.
Порядок ступеней:
1. Exact / prefix match (icontains)
2. Multi-word: все точные слова запроса должны встретиться
3. Поиск по буквенно-цифровому коду (если включено)
4. Учёт опечаток: пословный pg_trgm по нормализованному search_text
5. Варианты раскладки / Shift / Caps → icontains
6. Fuzzy fallback: опечатки для layout-вариантов

Режимы области поиска (search_in):
- 'all'      — по всем exact_fields (title + abstract + авторы + doi),
               с ранжированием: совпадение в title_fields → приоритет.
- 'title'    — только по title_fields.
- 'abstract' — только по body_fields.
"""
from dataclasses import dataclass

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db import connection
from django.db.models import (
    BooleanField,
    Case,
    F,
    IntegerField,
    Min,
    Q,
    QuerySet,
    Value,
    When,
)
from django.db.models.expressions import RawSQL
from django.db.models.functions import Greatest, Lower

from .config import SearchConfig
from .layout import get_layout_variants
from .normalizer import extract_normalized_code_from_query, normalize_text


@dataclass
class SearchResult:
    """Результат поиска с метаданными."""
    queryset: QuerySet
    query: str
    used_query: str | None = None
    match_type: str | None = None
    is_approximate: bool = False
    search_in: str | None = None


_SEARCH_IN_ORDER = ('title', 'abstract', 'authors', 'doi')
MAX_QUERY_LENGTH = 300
SHORT_TYPO_LENGTH = 3
SHORT_TYPO_MAX_DISTANCE = 1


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


def _format_search_in(modes: set[str]) -> str:
    """Каноническое строковое представление фактически применённых областей."""
    if 'all' in modes:
        return 'all'
    return ','.join(m for m in _SEARCH_IN_ORDER if m in modes)


def _dedupe_fields(fields: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for field_name in fields:
        if field_name not in seen:
            seen.add(field_name)
            result.append(field_name)
    return result


def _get_active_fields(modes: set[str], config: SearchConfig) -> list[str]:
    """Объединение полей всех активных режимов (без дубликатов)."""
    if 'all' in modes:
        return list(config.exact_fields)

    fields: list[str] = []
    if 'title' in modes:
        fields.extend(config.title_fields)
    if 'abstract' in modes:
        fields.extend(config.body_fields)
    if 'authors' in modes:
        fields.extend(config.author_fields)
    if 'doi' in modes:
        fields.extend(config.doi_fields)
    return _dedupe_fields(fields)


def _get_typo_fields(modes: set[str], config: SearchConfig) -> list[str]:
    """Поля для typo-ступени с учётом search_in.

    Для 'all' используется typo_fields (обычно нормализованный search_text).
    Для областей — их собственные поля. DOI исключён: триграммы на
    идентификаторах дают ложные совпадения.
    """
    if 'all' in modes:
        if config.typo_fields:
            return list(config.typo_fields)
        if 'search_text' in config.exact_fields:
            return ['search_text']
        return []

    fields: list[str] = []
    if 'title' in modes:
        fields.extend(config.title_fields)
    if 'abstract' in modes:
        fields.extend(config.body_fields)
    if 'authors' in modes:
        fields.extend(config.author_fields)
    return _dedupe_fields(fields)


def _should_rank_by_title(modes: set[str], rank_by_title: bool) -> bool:
    """Ранжировать по _title_match, только если это осмысленно."""
    if not rank_by_title:
        return False
    if 'all' in modes:
        return True
    # Ранжируем, если title входит в набор и есть ещё хотя бы одна область
    return 'title' in modes and len(modes) > 1


def _search_values(q_norm: str) -> list[str]:
    """Варианты запроса для icontains.

    Индекс/поля в БД могут содержать как «е», так и «ё», поэтому для
    нормализованного запроса с «е» пробуем также вариант с «ё».
    """
    values = [q_norm]
    if 'е' in q_norm:
        yo_value = q_norm.replace('е', 'ё')
        if yo_value not in values:
            values.append(yo_value)
    return values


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

    q = (query or '').strip()[:MAX_QUERY_LENGTH]
    modes = _parse_search_in(search_in, config)
    effective_search_in = _format_search_in(modes)
    if not q:
        return SearchResult(
            queryset=queryset.distinct(),
            query=q,
            search_in=effective_search_in,
        )

    active_fields = _get_active_fields(modes, config)
    rank_fields = (
        config.title_fields if _should_rank_by_title(modes, rank_by_title) else []
    )

    q_norm = normalize_text(q)
    q_values = _search_values(q_norm)

    # === Ступень 1: точное вхождение ===
    qs = _apply_icontains_ranked(
        queryset, active_fields, rank_fields, q_values, config.secondary_ordering
    )
    if qs.exists():
        return SearchResult(
            queryset=qs.distinct(),
            query=q,
            used_query=None,
            match_type='exact',
            is_approximate=False,
            search_in=effective_search_in,
        )

    # === Ступень 2: multi-word exact (все слова должны встретиться) ===
    words = q_norm.split()
    if len(words) > 1:
        qs = _match_all_words(
            queryset,
            active_fields,
            words,
            title_fields=rank_fields,
            secondary_ordering=config.secondary_ordering,
        )
        if qs.exists():
            return SearchResult(
                queryset=qs.distinct(),
                query=q,
                used_query=q,
                match_type='multiword',
                is_approximate=True,
                search_in=effective_search_in,
            )

    # === Ступень 3: поиск по коду ===
    if config.enable_code_search:
        code = extract_normalized_code_from_query(q)
        if code:
            code_fields = _resolve_code_fields(config, modes)
            qs = _match_code(
                queryset,
                code_fields,
                code,
                title_fields=rank_fields,
                secondary_ordering=config.secondary_ordering,
            )
            if qs.exists():
                return SearchResult(
                    queryset=qs.distinct(),
                    query=q,
                    used_query=q,
                    match_type='code',
                    is_approximate=True,
                    search_in=effective_search_in,
                )

    # === Ступень 4: опечатки (pg_trgm, пословно) ===
    qs = _typo_search(queryset, q_norm, modes, config)
    if qs.exists():
        return SearchResult(
            queryset=qs.distinct(),
            query=q,
            used_query=None,
            match_type='fuzzy',
            is_approximate=True,
            search_in=effective_search_in,
        )

    # === Ступень 5: варианты раскладки / Shift / Caps ===
    layout_candidates = _get_layout_candidates(q_norm, max_variants=6)
    layout_match = _find_first_layout_match(
        queryset, active_fields, layout_candidates
    )
    if layout_match is not None:
        variant, v_norm = layout_match
        qs = _apply_icontains_ranked(
            queryset,
            active_fields,
            rank_fields,
            _search_values(v_norm),
            config.secondary_ordering,
        )
        return SearchResult(
            queryset=qs.distinct(),
            query=q,
            used_query=variant,
            match_type='layout',
            is_approximate=False,
            search_in=effective_search_in,
        )

    # === Ступень 6: опечатки для layout-вариантов ===
    typo_variant = _find_first_typo_variant(
        queryset, modes, config, layout_candidates
    )
    if typo_variant is not None:
        variant, v_norm = typo_variant
        qs = _typo_search(queryset, v_norm, modes, config)
        return SearchResult(
            queryset=qs.distinct(),
            query=q,
            used_query=variant,
            match_type='fuzzy',
            is_approximate=True,
            search_in=effective_search_in,
        )

    # Ничего не найдено
    return SearchResult(
        queryset=queryset.none(),
        query=q,
        match_type=None,
        search_in=effective_search_in,
    )


def _resolve_code_fields(config: SearchConfig, modes: set[str]) -> list[str]:
    """Поля для ступени 'code' с учётом разобранных режимов."""
    if 'all' in modes:
        return config.code_fields or ['title']

    fields: list[str] = []
    if 'title' in modes:
        fields.extend(config.title_fields)
    if 'abstract' in modes:
        fields.extend(config.body_fields)
    if 'authors' in modes:
        fields.extend(config.author_fields)
    if 'doi' in modes:
        fields.extend(config.doi_fields)

    fields = _dedupe_fields(fields)
    return fields or (config.code_fields or ['title'])


def _icontains_q(fields: list[str], values: list[str]) -> Q:
    q = Q()
    for field_name in fields:
        for value in values:
            q |= Q(**{f'{field_name}__icontains': value})
    return q


def _get_layout_candidates(
    q_norm: str,
    max_variants: int = 6,
) -> list[tuple[str, str]]:
    """Готовит уникальные layout-варианты, исключая исходный запрос."""
    candidates: list[tuple[str, str]] = []
    tried_norm = {q_norm}
    for variant in get_layout_variants(q_norm, max_variants=max_variants):
        v_norm = normalize_text(variant)
        if v_norm in tried_norm:
            continue
        tried_norm.add(v_norm)
        candidates.append((variant, v_norm))
    return candidates


def _find_first_layout_match(
    queryset: QuerySet,
    active_fields: list[str],
    candidates: list[tuple[str, str]],
) -> tuple[str, str] | None:
    """Находит первый по приоритету layout-вариант, давший совпадения.

    Вместо отдельного EXISTS-запроса на каждый вариант выполняет один
    запрос с CASE-приоритетами и возвращает индекс победившего варианта.
    """
    if not candidates or not active_fields:
        return None

    whens = []
    for idx, (_, v_norm) in enumerate(candidates):
        condition = _icontains_q(active_fields, _search_values(v_norm))
        if condition:
            whens.append(When(condition, then=Value(idx)))
    if not whens:
        return None

    matched = (
        queryset.annotate(
            _layout_priority=Case(
                *whens,
                default=Value(-1),
                output_field=IntegerField(),
            )
        )
        .filter(_layout_priority__gte=0)
    )
    min_priority = matched.aggregate(min_priority=Min('_layout_priority'))[
        'min_priority'
    ]
    if min_priority is None:
        return None
    return candidates[min_priority]


def _apply_icontains_ranked(
    queryset: QuerySet,
    fields: list[str],
    title_fields: list[str],
    values: str | list[str],
    secondary_ordering: tuple[str, ...] = (),
) -> QuerySet:
    """icontains по списку полей через OR + опциональное ранжирование."""
    if isinstance(values, str):
        values = [values]
    values = [v for v in values if v]
    if not values or not fields:
        return queryset.none()

    q = _icontains_q(fields, values)
    qs = queryset.filter(q)

    if title_fields:
        whens = []
        for field_name in title_fields:
            title_q = Q()
            for value in values:
                title_q |= Q(**{f'{field_name}__icontains': value})
            whens.append(When(title_q, then=Value(1)))
        qs = (
            qs.annotate(
                _title_match=Case(
                    *whens, default=Value(0), output_field=IntegerField()
                )
            )
            .order_by('-_title_match', *secondary_ordering)
        )

    return qs


def _typo_search(
    queryset: QuerySet,
    query: str,
    modes: set[str],
    config: SearchConfig,
) -> QuerySet:
    """Пословный typo-поиск через pg_trgm.

    Каждое слово запроса длиной >= typo_min_length должно иметь достаточное
    сходство хотя бы с одним из активных полей. Слова короче порога ищутся
    как точная подстрока (чтобы короткие слова не давали шумных совпадений).
    """
    words = _unique_words(query)
    if not words:
        return queryset.none()

    fields = _get_typo_fields(modes, config)
    if not fields:
        return queryset.none()

    qs = queryset
    score_aliases: list[str] = []

    for idx, word in enumerate(words):
        if len(word) == SHORT_TYPO_LENGTH:
            qs, word_q = _short_word_condition(
                qs,
                fields,
                word,
                prefix=f'short_typo_{idx}',
            )
            qs = qs.filter(word_q)
            continue

        if len(word) < config.typo_min_length:
            word_q = Q()
            for field_name in fields:
                word_q |= Q(**{f'{field_name}__icontains': word})
            qs = qs.filter(word_q)
            continue

        similarity_expressions = [
            _typo_similarity_expression(word, field_name)
            for field_name in fields
        ]

        if len(similarity_expressions) == 1:
            similarity_expr = similarity_expressions[0]
        else:
            similarity_expr = Greatest(*similarity_expressions)

        alias = f'typo_sim_{idx}'
        qs = qs.annotate(**{alias: similarity_expr})
        threshold = _typo_threshold_for_word(word, config)
        qs = qs.filter(**{f'{alias}__gte': threshold})
        score_aliases.append(alias)

    if not score_aliases:
        return qs

    score_expr = F(score_aliases[0])
    for alias in score_aliases[1:]:
        score_expr = score_expr + F(alias)
    qs = qs.annotate(typo_score=score_expr)

    order_fields = ['-typo_score']
    for order_field in (*config.secondary_ordering, *queryset.query.order_by):
        if order_field and order_field not in order_fields:
            order_fields.append(order_field)
    return qs.order_by(*order_fields)


def _typo_similarity_expression(word: str, field_name: str):
    field_expr = F(field_name) if field_name == 'search_text' else Lower(field_name)
    return TrigramWordSimilarity(Value(word), field_expr)


def _short_word_typo_expression(word: str, field_name: str):
    """Levenshtein-проверка короткого слова по токенам поля.

    pg_trgm плохо работает на 3-буквенных словах, поэтому для них
    используется расстояние Левенштейна (расширение fuzzystrmatch).
    """
    quoted_field = connection.ops.quote_name(field_name)
    return RawSQL(
        f"EXISTS ("
        f"SELECT 1 FROM regexp_split_to_table("
        f"LOWER(COALESCE({quoted_field}, '')), '[^[:alpha:]]+') AS token "
        f"WHERE token <> '' AND levenshtein(token, %s) <= %s"
        f")",
        (word, SHORT_TYPO_MAX_DISTANCE),
        output_field=BooleanField(),
    )


def _short_word_condition(
    queryset: QuerySet,
    fields: list[str],
    word: str,
    prefix: str,
) -> tuple[QuerySet, Q]:
    """Строит условие для короткого слова: Levenshtein для обычных полей,
    точная подстрока — для связанных (M2M) полей."""
    word_q = Q()
    for field_idx, field_name in enumerate(fields):
        if '__' in field_name:
            word_q |= Q(**{f'{field_name}__icontains': word})
            continue
        alias = f'{prefix}_{field_idx}'
        queryset = queryset.annotate(
            **{alias: _short_word_typo_expression(word, field_name)}
        )
        word_q |= Q(**{alias: True})
    return queryset, word_q


def _typo_threshold_for_word(word: str, config: SearchConfig) -> float:
    """Адаптивный порог: короткие слова требуют большей похожести."""
    threshold = config.typo_threshold
    if len(word) <= 4:
        return max(threshold, 0.4)
    if len(word) <= 6:
        return max(threshold, 0.35)
    return threshold


def _unique_words(text: str) -> list[str]:
    return list(dict.fromkeys(normalize_text(text).split()))


def _find_first_typo_variant(
    queryset: QuerySet,
    modes: set[str],
    config: SearchConfig,
    candidates: list[tuple[str, str]],
) -> tuple[str, str] | None:
    """Находит первый по приоритету layout-вариант с typo-совпадением.

    Один запрос вместо цикла по вариантам с отдельными EXISTS.
    """
    if not candidates:
        return None

    fields = _get_typo_fields(modes, config)
    if not fields:
        return None

    qs = queryset
    whens = []
    for variant_idx, (_, v_norm) in enumerate(candidates):
        words = _unique_words(v_norm)
        if not words:
            continue

        variant_q = Q()
        for word_idx, word in enumerate(words):
            if len(word) == SHORT_TYPO_LENGTH:
                qs, word_q = _short_word_condition(
                    qs,
                    fields,
                    word,
                    prefix=f'fallback_short_typo_{variant_idx}_{word_idx}',
                )
                variant_q &= word_q
                continue

            if len(word) < config.typo_min_length:
                word_q = Q()
                for field_name in fields:
                    word_q |= Q(**{f'{field_name}__icontains': word})
                variant_q &= word_q
                continue

            expressions = [
                _typo_similarity_expression(word, field_name)
                for field_name in fields
            ]
            similarity_expr = (
                expressions[0] if len(expressions) == 1
                else Greatest(*expressions)
            )
            alias = f'fallback_typo_sim_{variant_idx}_{word_idx}'
            qs = qs.annotate(**{alias: similarity_expr})
            threshold = _typo_threshold_for_word(word, config)
            variant_q &= Q(**{f'{alias}__gte': threshold})

        if variant_q:
            whens.append(When(variant_q, then=Value(variant_idx)))

    if not whens:
        return None

    matched = (
        qs.annotate(
            _fallback_typo_priority=Case(
                *whens,
                default=Value(-1),
                output_field=IntegerField(),
            )
        )
        .filter(_fallback_typo_priority__gte=0)
    )
    min_priority = matched.aggregate(min_priority=Min('_fallback_typo_priority'))[
        'min_priority'
    ]
    if min_priority is None:
        return None
    return candidates[min_priority]


def _match_code(
    queryset: QuerySet,
    fields: list[str],
    code: str,
    title_fields: list[str] | tuple[str, ...] = (),
    secondary_ordering: tuple[str, ...] = (),
) -> QuerySet:
    """Поиск по коду: нормализованная форма кода в одном из полей."""
    q = Q()
    for field_name in fields:
        q |= Q(**{f'{field_name}__icontains': code})
    qs = queryset.filter(q)

    if title_fields:
        whens = [
            When(**{f'{field_name}__icontains': code}, then=Value(1))
            for field_name in title_fields
        ]
        qs = qs.annotate(
            _title_match=Case(
                *whens, default=Value(0), output_field=IntegerField()
            )
        ).order_by('-_title_match', *secondary_ordering)
    elif secondary_ordering:
        qs = qs.order_by(*secondary_ordering)

    return qs


def _match_all_words(
    queryset: QuerySet,
    fields: list[str],
    words: list[str],
    title_fields: list[str] | tuple[str, ...] = (),
    secondary_ordering: tuple[str, ...] = (),
) -> QuerySet:
    """Все слова запроса должны встретиться (AND по словам, OR по полям)."""
    q_combined = Q()
    for word in words:
        if len(word) < 2:
            continue
        q_word = Q()
        for value in _search_values(word):
            for field_name in fields:
                q_word |= Q(**{f'{field_name}__icontains': value})
        q_combined &= q_word
    if not q_combined:
        return queryset.none()
    qs = queryset.filter(q_combined)

    if title_fields:
        title_combined = Q()
        has_words = False
        for word in words:
            if len(word) < 2:
                continue
            has_words = True
            title_word_q = Q()
            for value in _search_values(word):
                for field_name in title_fields:
                    title_word_q |= Q(**{f'{field_name}__icontains': value})
            title_combined &= title_word_q
        if has_words and title_combined:
            qs = qs.annotate(
                _title_match=Case(
                    When(title_combined, then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                )
            ).order_by('-_title_match', *secondary_ordering)

    return qs
