# core/search/layout.py
"""
Конвертер раскладки клавиатуры (перенос с фронта keyboardLayout.ts).
Поддерживает:
- полную конвертацию строки (все символы, включая цифры, спецсимволы, Shift-варианты)
- определение направления конвертации
- умную генерацию вариантов (с разбиением на слова)
- альтернативы спецсимволов с той же клавиши (Shift-варианты)
"""
import re
from functools import lru_cache
from typing import Dict, List, Tuple

# ============================================================================
# Единый источник правды: физические клавиши
# Формат: (en_lower, en_upper, ru_lower, ru_upper)
# ============================================================================
_PHYSICAL_KEYS: List[Tuple[str, str, str, str]] = [
    # Буквы (верхний ряд)
    ('q', 'Q', 'й', 'Й'),
    ('w', 'W', 'ц', 'Ц'),
    ('e', 'E', 'у', 'У'),
    ('r', 'R', 'к', 'К'),
    ('t', 'T', 'е', 'Е'),
    ('y', 'Y', 'н', 'Н'),
    ('u', 'U', 'г', 'Г'),
    ('i', 'I', 'ш', 'Ш'),
    ('o', 'O', 'щ', 'Щ'),
    ('p', 'P', 'з', 'З'),
    ('[', '{', 'х', 'Х'),
    (']', '}', 'ъ', 'Ъ'),
    ('\\', '|', '\\', '/'),

    # Буквы (средний ряд)
    ('a', 'A', 'ф', 'Ф'),
    ('s', 'S', 'ы', 'Ы'),
    ('d', 'D', 'в', 'В'),
    ('f', 'F', 'а', 'А'),
    ('g', 'G', 'п', 'П'),
    ('h', 'H', 'р', 'Р'),
    ('j', 'J', 'о', 'О'),
    ('k', 'K', 'л', 'Л'),
    ('l', 'L', 'д', 'Д'),
    (';', ':', 'ж', 'Ж'),
    ("'", '"', 'э', 'Э'),

    # Буквы (нижний ряд)
    ('z', 'Z', 'я', 'Я'),
    ('x', 'X', 'ч', 'Ч'),
    ('c', 'C', 'с', 'С'),
    ('v', 'V', 'м', 'М'),
    ('b', 'B', 'и', 'И'),
    ('n', 'N', 'т', 'Т'),
    ('m', 'M', 'ь', 'Ь'),
    (',', '<', 'б', 'Б'),
    ('.', '>', 'ю', 'Ю'),
    ('/', '?', '.', ','),

    # Цифры и спецсимволы (верхний ряд цифр)
    ('`', '~', 'ё', 'Ё'),
    ('1', '!', '1', '!'),
    ('2', '@', '2', '"'),
    ('3', '#', '3', '№'),
    ('4', '$', '4', ';'),
    ('5', '%', '5', '%'),
    ('6', '^', '6', ':'),
    ('7', '&', '7', '?'),
    ('8', '*', '8', '*'),
    ('9', '(', '9', '('),
    ('0', ')', '0', ')'),
    ('-', '_', '-', '_'),
    ('=', '+', '=', '+'),
]

# ============================================================================
# Автоматическая генерация маппингов из единого источника правды
# ============================================================================
def _generate_layout_maps() -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Генерирует прямой (EN→RU) и обратный (RU→EN) маппинги
    из списка физических клавиш.
    """
    en_to_ru: Dict[str, str] = {}
    ru_to_en: Dict[str, str] = {}

    for en_lower, en_upper, ru_lower, ru_upper in _PHYSICAL_KEYS:
        # Прямой маппинг: EN → RU
        en_to_ru[en_lower] = ru_lower
        en_to_ru[en_upper] = ru_upper

        # Обратный маппинг: RU → EN
        ru_to_en[ru_lower] = en_lower
        ru_to_en[ru_upper] = en_upper

    return en_to_ru, ru_to_en


LAYOUT_MAP_EN_TO_RU, LAYOUT_MAP_RU_TO_EN = _generate_layout_maps()


def _generate_shift_to_base() -> Dict[str, str]:
    """Маппинг Shift/Caps-варианта символа на его базовый (без Shift) символ."""
    shift_to_base: Dict[str, str] = {}
    for en_lower, en_upper, ru_lower, ru_upper in _PHYSICAL_KEYS:
        for shifted, base in ((en_upper, en_lower), (ru_upper, ru_lower)):
            if shifted and shifted != base and shifted not in shift_to_base:
                shift_to_base[shifted] = base
    return shift_to_base


SHIFT_TO_BASE = _generate_shift_to_base()


def convert_shift(text: str) -> str:
    """Снимает зажатый Shift/Caps: uppercase → lower, Shift-символ → базовый."""
    if not text:
        return text
    return ''.join(SHIFT_TO_BASE.get(ch, ch) for ch in text)

# ============================================================================
# Автоматическая генерация альтернатив символов
# ============================================================================
def _generate_key_alternatives() -> Dict[str, Tuple[str, ...]]:
    """
    Генерирует альтернативы для каждого символа — все символы, которые
    можно набрать на тех же физических клавишах (в любой раскладке и с любым Shift).

    Если символ встречается на НЕСКОЛЬКИХ физических клавишах
    (';', ':', ',', '.', '/', '"'), альтернативы берутся с ОБЕИХ клавиш:
    мы не знаем, на какой именно клавише набрал пользователь, поэтому
    для поиска корректно рассматривать все варианты.

    Порядок детерминированный: сначала символы с «домашней» клавиши
    (en_lower > en_upper > ru_lower > ru_upper), затем — с остальных.
    """
    # 1. «Домашняя» клавиша для каждого символа — по приоритету позиции
    home_key: Dict[str, Tuple[str, str, str, str]] = {}
    for pos in range(4):
        for key in _PHYSICAL_KEYS:
            sym = key[pos]
            if sym not in home_key:
                home_key[sym] = key

    # 2. Для каждого символа собираем все клавиши, на которых он встречается
    keys_for_symbol: Dict[str, List[Tuple[str, str, str, str]]] = {}
    for key in _PHYSICAL_KEYS:
        for sym in dict.fromkeys(key):
            keys_for_symbol.setdefault(sym, []).append(key)

    alternatives: Dict[str, Tuple[str, ...]] = {}
    for sym, home in home_key.items():
        ordered_keys = [home]
        ordered_keys.extend(
            key for key in keys_for_symbol.get(sym, []) if key != home
        )
        alts: List[str] = []
        for key in ordered_keys:
            for alt in key:
                if alt != sym and alt not in alts:
                    alts.append(alt)
        alternatives[sym] = tuple(alts)

    return alternatives


KEY_ALTERNATIVES: Dict[str, Tuple[str, ...]] = _generate_key_alternatives()


def convert_layout(text: str, direction: str = 'auto') -> str:
    """
    Конвертирует раскладку.
    direction: 'en->ru', 'ru->en', 'auto' (автоопределение).
    """
    if not text:
        return text

    if direction == 'auto':
        direction = detect_layout_direction(text)
        if not direction:
            return text

    mapping = {
        'en->ru': LAYOUT_MAP_EN_TO_RU,
        'ru->en': LAYOUT_MAP_RU_TO_EN,
    }.get(direction)

    if not mapping:
        return text

    # Простая замена каждого символа по маппингу
    return ''.join(mapping.get(ch, ch) for ch in text)


def detect_layout_direction(text: str) -> str | None:
    """Определяет направление конвертации по преобладающему алфавиту."""
    has_latin = bool(re.search(r'[a-zA-Z]', text))
    has_cyrillic = bool(re.search(r'[а-яА-ЯёЁ]', text))

    if has_latin and not has_cyrillic:
        return 'en->ru'
    if has_cyrillic and not has_latin:
        return 'ru->en'
    return None


def get_symbol_alternatives(symbol: str) -> List[str]:
    """
    Возвращает список альтернативных символов для данного символа
    (с тех же физических клавиш).
    """
    return list(KEY_ALTERNATIVES.get(symbol, ()))


def _special_symbol_alternatives(symbol: str) -> List[str]:
    """
    Альтернативы для посимвольной замены: только не-буквенные символы
    (Shift-варианты цифр/спецсимволов и коллизии клавиш).
    Буквенные раскладки обрабатываются на уровне слов, чтобы не создавать
    комбинаторный взрыв и смешанные слова.
    """
    if symbol.isalpha():
        return []
    return [
        alt for alt in KEY_ALTERNATIVES.get(symbol, ())
        if alt != symbol and alt.lower() != symbol.lower()
    ]


def generate_alternative_variants(query: str, max_variants: int = 4) -> List[str]:
    """
    Генерирует варианты запроса с заменой спецсимволов/цифр на их
    Shift-альтернативы с той же физической клавиши.

    Например:
    - "test@2024" → ["test22024", 'test"2024', ...]
    - "C++#code" → ["C++3code", "C++№code", ...]

    Порядок детерминированный, количество ограничено max_variants.
    """
    if not query or max_variants <= 0:
        return []

    variants: List[str] = []
    seen: set[str] = set()

    for pos, ch in enumerate(query):
        for alt_ch in _special_symbol_alternatives(ch):
            if len(variants) >= max_variants:
                return variants
            variant = query[:pos] + alt_ch + query[pos + 1:]
            if variant != query and variant not in seen:
                seen.add(variant)
                variants.append(variant)

    return variants


_LATIN_RE = re.compile(r'[A-Za-z]')
_CYRILLIC_RE = re.compile(r'[а-яА-ЯёЁ]')


def _convert_latin_chars_to_ru(word: str) -> str:
    return ''.join(
        LAYOUT_MAP_EN_TO_RU.get(ch, ch) if _LATIN_RE.match(ch) else ch
        for ch in word
    )


def _convert_cyrillic_chars_to_en(word: str) -> str:
    return ''.join(
        LAYOUT_MAP_RU_TO_EN.get(ch, ch) if _CYRILLIC_RE.match(ch) else ch
        for ch in word
    )


def _get_word_options(word: str) -> List[str]:
    """Варианты конвертации одного слова.

    Для смешанных слов (часть букв латиницей, часть кириллицей)
    конвертируется только меньшинство в сторону доминирующего алфавита.
    """
    options = [word]
    latin_count = len(_LATIN_RE.findall(word))
    cyrillic_count = len(_CYRILLIC_RE.findall(word))
    candidates: List[str] = []

    if latin_count and not cyrillic_count:
        converted = convert_layout(word, 'en->ru')
        if converted and converted != word:
            candidates.append(converted)
    elif cyrillic_count and not latin_count:
        converted = convert_layout(word, 'ru->en')
        if converted and converted != word:
            candidates.append(converted)
    elif latin_count and cyrillic_count:
        if cyrillic_count >= latin_count:
            converted = _convert_latin_chars_to_ru(word)
            if converted and converted != word:
                candidates.append(converted)
        if latin_count >= cyrillic_count:
            converted = _convert_cyrillic_chars_to_en(word)
            if converted and converted != word and converted not in candidates:
                candidates.append(converted)

    for converted in candidates:
        if converted not in options:
            options.append(converted)
    return options


def _word_layout_variants(query: str, max_variants: int) -> List[str]:
    """
    Генерирует варианты конвертации отдельных слов.
    Слова с цифрами конвертируются: буквы меняются, цифры сохраняются.
    Для запросов длиннее 5 слов генерируются только одиночные конверсии,
    приоритет — словам из миноритарного алфавита запроса.
    """
    words = query.split(' ')
    if not words or not any(words):
        return []

    word_options = [_get_word_options(word) for word in words]

    if len(words) == 1:
        return [
            option for option in word_options[0][1:]
            if option != query
        ][:max_variants]

    if len(words) > 5:
        latin_total = len(_LATIN_RE.findall(query))
        cyrillic_total = len(_CYRILLIC_RE.findall(query))
        if cyrillic_total > latin_total:
            majority = 'cyrillic'
        elif latin_total > cyrillic_total:
            majority = 'latin'
        else:
            majority = None

        def _majority_score(text: str) -> int:
            if majority == 'cyrillic':
                return len(_CYRILLIC_RE.findall(text))
            if majority == 'latin':
                return len(_LATIN_RE.findall(text))
            return 0

        entries: List[Tuple[int, int, str]] = []
        for idx, options in enumerate(word_options):
            base_score = _majority_score(options[0])
            for option in options[1:]:
                priority = 0 if _majority_score(option) > base_score else 1
                entries.append((priority, idx, option))
        entries.sort(key=lambda item: (item[0], item[1]))

        result: List[str] = []
        seen: set[str] = set()
        for _, idx, option in entries:
            variant_words = list(words)
            variant_words[idx] = option
            text = ' '.join(variant_words)
            if text != query and text not in seen:
                seen.add(text)
                result.append(text)
                if len(result) >= max_variants:
                    break
        return result

    combos: List[Tuple[int, str]] = []

    def _generate(idx: int, current: List[str], converted_count: int) -> None:
        if idx == len(word_options):
            if converted_count:
                combos.append((converted_count, ' '.join(current)))
            return
        for option_idx, option in enumerate(word_options[idx]):
            current.append(option)
            _generate(idx + 1, current, converted_count + (option_idx > 0))
            current.pop()

    _generate(0, [], 0)
    combos.sort(key=lambda item: item[0])

    result: List[str] = []
    seen: set[str] = set()
    for _, text in combos:
        if text != query and text not in seen:
            seen.add(text)
            result.append(text)
            if len(result) >= max_variants:
                break
    return result


@lru_cache(maxsize=512)
def _get_layout_variants_cached(query: str, max_variants: int) -> Tuple[str, ...]:
    variants: List[str] = []
    seen: set[str] = set()

    def _add(variant: str | None) -> None:
        if (
            variant
            and variant != query
            and variant not in seen
            and len(variants) < max_variants
        ):
            seen.add(variant)
            variants.append(variant)

    q = query.strip()
    if not q or max_variants <= 0:
        return ()

    # 1. Конвертация всей строки целиком
    direction = detect_layout_direction(q)
    if direction:
        converted = convert_layout(q, direction)
        _add(converted)
        # Комбинация: неверная раскладка + зажатый Shift
        _add(convert_shift(converted))

    # 2. Снятие зажатого Shift/Caps
    _add(convert_shift(q))
    _add(q.lower())

    # 3. Пословная конвертация для смешанной раскладки
    for variant in _word_layout_variants(q, max_variants):
        _add(variant)
        if len(variants) >= max_variants:
            break

    # 4. Посимвольные Shift/спецсимвольные альтернативы
    if len(variants) < max_variants:
        for variant in generate_alternative_variants(
            q, max_variants=max_variants - len(variants)
        ):
            _add(variant)

    return tuple(variants[:max_variants])


def get_layout_variants(query: str, max_variants: int = 8) -> list[str]:
    """
    Умная генерация вариантов раскладки и Shift/Caps.

    Порядок детерминированный:
    1. конвертация всей строки + сочетание с зажатым Shift;
    2. снятие зажатого Shift/Caps;
    3. конвертация отдельных слов (включая слова с цифрами);
    4. Shift/спецсимвольные альтернативы.

    Возвращает не более max_variants вариантов, не включая исходную строку
    (если она совпадает с запросом).
    """
    q = re.sub(r'\s+', ' ', query or '').strip()
    if not q:
        return []
    return list(_get_layout_variants_cached(q, max_variants))
