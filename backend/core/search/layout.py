# core/search/layout.py
"""
Конвертер раскладки клавиатуры (перенос с фронта keyboardLayout.ts).
Поддерживает:
- полную конвертацию строки
- определение направления конвертации
- умную генерацию вариантов (с разбиением на слова)
- альтернативы спецсимволов с той же клавиши (Shift-варианты)
"""
import re
from typing import Dict, List, Set

# ============================================================================
# Базовый маппинг раскладки (строчные буквы)
# ============================================================================
_LAYOUT_EN_TO_RU_LOWER = {
    'q': 'й', 'w': 'ц', 'e': 'у', 'r': 'к', 't': 'е', 'y': 'н',
    'u': 'г', 'i': 'ш', 'o': 'щ', 'p': 'з',
    '[': 'х', ']': 'ъ',
    'a': 'ф', 's': 'ы', 'd': 'в', 'f': 'а', 'g': 'п', 'h': 'р',
    'j': 'о', 'k': 'л', 'l': 'д',
    ';': 'ж', "'": 'э',
    'z': 'я', 'x': 'ч', 'c': 'с', 'v': 'м', 'b': 'и', 'n': 'т',
    'm': 'ь', ',': 'б', '.': 'ю', '`': 'ё',
}

# ============================================================================
# Маппинг заглавных букв (EN → RU)
# ============================================================================
_LAYOUT_EN_TO_RU_UPPER = {k.upper(): v.upper() for k, v in _LAYOUT_EN_TO_RU_LOWER.items()}

# ============================================================================
# Полный маппинг EN → RU (строчные + заглавные + спецсимволы)
# ============================================================================
LAYOUT_MAP_EN_TO_RU = {**_LAYOUT_EN_TO_RU_LOWER, **_LAYOUT_EN_TO_RU_UPPER}

# Добавляем спецсимволы (не имеют регистра, но важны для конвертации)
LAYOUT_MAP_EN_TO_RU.update({
    '"': 'Э',  # Shift+' в EN = Э в RU (заглавная, та же клавиша)
    ':': 'Ж',  # Shift+; в EN = Ж в RU
    '<': 'Б',  # Shift+, в EN = Б в RU
    '>': 'Ю',  # Shift+. в EN = Ю в RU
    '?': ',',  # Shift+/ в EN = , в RU (Shift+.)
    '{': 'Х',  # Shift+[ в EN = Х в RU
    '}': 'Ъ',  # Shift+] в EN = Ъ в RU
    '|': '/',  # Shift+\ в EN = / в RU
    '~': 'Ё',  # Shift+` в EN = Ё в RU
})

LAYOUT_MAP_EN_TO_RU.update({
    "'": 'э',  # апостроф (без Shift) → строчная э
    ';': 'ж',  # точка с запятой (без Shift) → строчная ж
    ',': 'б',  # запятая (без Shift) → строчная б
    '.': 'ю',  # точка (без Shift) → строчная ю
    '/': '.',  # слэш (без Shift) → точка
    '[': 'х',  # открывающая скобка (без Shift) → строчная х
    ']': 'ъ',  # закрывающая скобка (без Shift) → строчная ъ
    '\\': '/', # обратный слэш (без Shift) → слэш
    '`': 'ё',  # ё (без Shift) → строчная ё
})

# ============================================================================
# Полный маппинг RU → EN (обратный)
# ============================================================================
LAYOUT_MAP_RU_TO_EN = {v: k for k, v in LAYOUT_MAP_EN_TO_RU.items()}

# Корректируем обратный маппинг для спецсимволов
# (потому что несколько EN-символов могут маппиться в один RU-символ)
LAYOUT_MAP_RU_TO_EN.update({
    'э': "'",   # э → ' (без Shift)
    'Э': '"',   # Э → " (с Shift)
    'ж': ';',   # ж → ; (без Shift)
    'Ж': ':',   # Ж → : (с Shift)
    'б': ',',   # б → , (без Shift)
    'Б': '<',   # Б → < (с Shift)
    'ю': '.',   # ю → . (без Shift)
    'Ю': '>',   # Ю → > (с Shift)
    'х': '[',   # х → [ (без Shift)
    'Х': '{',   # Х → { (с Shift)
    'ъ': ']',   # ъ → ] (без Shift)
    'Ъ': '}',   # Ъ → } (с Shift)
    'ё': '`',   # ё → ` (без Shift)
    'Ё': '~',   # Ё → ~ (с Shift)
})

# ============================================================================
# Альтернативы спецсимволов (Shift-варианты на цифровых клавишах)
# Формат: символ → список альтернатив (с той же физической клавиши)
# ============================================================================
KEY_ALTERNATIVES: Dict[str, List[str]] = {
    # Цифры и их Shift-варианты (EN раскладка)
    '1': ['!'],
    '!': ['1'],
    '2': ['@', '"'],  # @ - EN Shift+2, " - RU Shift+2
    '@': ['2', '"'],
    '"': ['2', '@'],
    '3': ['#', '№'],  # # - EN Shift+3, № - RU Shift+3
    '#': ['3', '№'],
    '№': ['3', '#'],
    '4': ['$'],
    '$': ['4'],
    '5': ['%'],
    '%': ['5'],
    '6': ['^', ':'],  # ^ - EN Shift+6, : - RU Shift+6
    '^': ['6', ':'],
    ':': ['6', '^'],
    '7': ['&', '?'],  # & - EN Shift+7, ? - RU Shift+7
    '&': ['7', '?'],
    '?': ['7', '&'],
    '8': ['*'],
    '*': ['8'],
    '9': ['('],
    '(': ['9'],
    '0': [')'],
    ')': ['0'],
    
    # Спецсимволы на буквенных клавишах (Shift-варианты)
    ';': [':'],
    ':': [';'],
    "'": ['"'],
    '"': ["'", '2', '@'],
    ',': ['<'],
    '<': [','],
    '.': ['>'],
    '>': ['.'],
    '/': ['?'],
    '?': ['/'],
    
    # Скобки и другие символы
    '[': ['{'],
    '{': ['['],
    ']': ['}'],
    '}': [']'],
    '\\': ['|'],
    '|': ['\\'],
    '`': ['~'],
    '~': ['`'],
}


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