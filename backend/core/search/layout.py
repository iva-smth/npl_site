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
from typing import Dict, List, Set, Tuple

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

# ============================================================================
# Автоматическая генерация альтернатив символов
# ============================================================================
def _generate_key_alternatives() -> Dict[str, List[str]]:
    """
    Генерирует альтернативы для каждого символа — все символы, которые
    можно набрать на той же физической клавише (в любой раскладке и с любым Shift).

    Если символ встречается на НЕСКОЛЬКИХ физических клавишах
    (';', ':', ',', '.', '/'), альтернативы берутся с ОБЕИХ клавиш:
    мы не знаем, на какой именно клавише набрал пользователь, поэтому
    для поиска корректно рассматривать все варианты.

    Порядок: сначала альтернативы с «домашней» клавиши
    (en_lower > en_upper > ru_lower > ru_upper), затем — с остальных.
    Это гарантирует, что при ограничении max_variants первыми
    окажутся наиболее вероятные альтернативы.
    """
    # 1. «Домашняя» клавиша для каждого символа — по приоритету позиции
    home_key: Dict[str, Tuple[str, str, str, str]] = {}
    for pos in range(4):
        for key in _PHYSICAL_KEYS:
            sym = key[pos]
            if sym not in home_key:
                home_key[sym] = key

    # 2. Сначала — альтернативы с домашней клавиши
    alternatives: Dict[str, List[str]] = {}
    for sym, key in home_key.items():
        alts: List[str] = []
        for alt in key:
            if alt != sym and alt not in alts:
                alts.append(alt)
        alternatives[sym] = alts

    # 3. Затем — с остальных клавиш, где встречается символ
    for en_lower, en_upper, ru_lower, ru_upper in _PHYSICAL_KEYS:
        for sym in (en_lower, en_upper, ru_lower, ru_upper):
            if sym not in alternatives:
                alternatives[sym] = []
            for alt in (en_lower, en_upper, ru_lower, ru_upper):
                if alt != sym and alt not in alternatives[sym]:
                    alternatives[sym].append(alt)

    return alternatives

KEY_ALTERNATIVES: Dict[str, List[str]] = _generate_key_alternatives()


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
    (с той же физической клавиши).
    """
    return KEY_ALTERNATIVES.get(symbol, [])


def generate_alternative_variants(query: str, max_variants: int = 4) -> List[str]:
    """
    Генерирует варианты запроса с заменой спецсимволов на их альтернативы.
    
    Например:
    - "test@2024" → ["test22024", "test\"2024"]
    - "C++#code" → ["C++3code", "C++№code"]
    
    Ограничивает количество вариантов, чтобы избежать комбинаторного взрыва.
    """
    if not query:
        return []
    
    variants: Set[str] = set()
    
    # Находим позиции всех спецсимволов, у которых есть альтернативы
    special_positions = []
    for i, ch in enumerate(query):
        alts = get_symbol_alternatives(ch)
        if alts:
            special_positions.append((i, ch, alts))
    
    # Если нет спецсимволов с альтернативами - возвращаем пустой список
    if not special_positions:
        return []
    
    # Генерируем варианты, заменяя по одному спецсимволу за раз
    # (чтобы не было комбинаторного взрыва)
    for pos, original_ch, alts in special_positions:
        if len(variants) >= max_variants:
            break
        
        for alt_ch in alts:
            if len(variants) >= max_variants:
                break
            
            # Создаём вариант с заменой этого символа
            variant = query[:pos] + alt_ch + query[pos+1:]
            if variant != query:
                variants.add(variant)
    
    return list(variants)[:max_variants]


def get_layout_variants(query: str, max_variants: int = 8) -> list[str]:
    """
    Умная генерация вариантов раскладки.
    Разбивает запрос на слова и генерирует комбинации,
    чтобы обработать случаи, когда раскладка забыта только в одном слове.
    Также учитывает альтернативы спецсимволов.
    """
    q = query.strip()
    if not q:
        return []
    
    variants: set[str] = {q}
    
    # === 1. Генерируем варианты с альтернативами спецсимволов ===
    alt_variants = generate_alternative_variants(q, max_variants=4)
    variants.update(alt_variants)
    
    # === 2. Генерируем варианты конвертации раскладки ===
    words = q.split()
    
    # Защита от комбинаторного взрыва
    if len(words) > 5:
        converted = convert_layout(q, 'auto')
        if converted and converted != q:
            variants.add(converted)
        return list(variants)[:max_variants]
    
    # Для каждого слова: [оригинал, (возможно) конвертированный]
    word_variants: list[list[str]] = []
    for word in words:
        has_latin = bool(re.search(r'[a-zA-Z]', word))
        has_cyrillic = bool(re.search(r'[а-яА-ЯёЁ]', word))
        has_digits = bool(re.search(r'\d', word))
        
        # Слова с цифрами или смешанные не конвертируем
        if has_digits or (has_latin and has_cyrillic):
            word_variants.append([word])
            continue
        
        if has_latin:
            converted = convert_layout(word, 'en->ru')
        elif has_cyrillic:
            converted = convert_layout(word, 'ru->en')
        else:
            word_variants.append([word])
            continue
        
        if converted and converted != word:
            word_variants.append([word, converted])
        else:
            word_variants.append([word])
    
    # Декартово произведение для слов
    def generate(arr: list[list[str]], idx: int, current: list[str]) -> None:
        if len(variants) >= max_variants:
            return
        if idx == len(arr):
            variants.add(' '.join(current))
            return
        for opt in arr[idx]:
            generate(arr, idx + 1, current + [opt])
    
    generate(word_variants, 0, [])
    
    return list(variants)[:max_variants]