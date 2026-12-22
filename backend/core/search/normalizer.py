# core/search/normalizer.py
"""
Нормализация текста для поиска:
- приведение к нижнему регистру
- замена ё → е
- схлопывание любых пробелов (включая Tab и переводы строк)
- извлечение буквенно-цифровых кодов из title
- гомоглифы кириллица ↔ латиница
"""
import re

# Гомоглифы: визуально одинаковые буквы кириллицы и латиницы
HOMOGLYPH_CYR_TO_LAT = {
    'а': 'a', 'в': 'b', 'е': 'e', 'к': 'k', 'м': 'm',
    'н': 'h', 'о': 'o', 'р': 'p', 'с': 'c', 'т': 't',
    'у': 'y', 'х': 'x',
}
HOMOGLYPH_LAT_TO_CYR = {v: k for k, v in HOMOGLYPH_CYR_TO_LAT.items()}

# Паттерн для извлечения буквенно-цифрового кода из title.
# Поддерживает:
# - буквы → цифры: "ИУЭ-1", "ГВИ-500", "DPO70000", "ВК-500", "TMH 261";
# - цифры → буквы: "500D", "3D";
# - буквы с обеих сторон: "ab12cd".
CODE_PATTERN = re.compile(
    r'\b('
    r'(?:'
    r'[A-Za-zА-Яа-яЁё]{1,10}[.\-]?\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]*'
    r'|[A-ZА-ЯЁ]{1,10}\s+\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]*'
    r'|[A-Za-zА-Яа-яЁё]{1,3}\s+\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]*'
    r'|\d+(?:[.\-]\d+)*[A-Za-zА-Яа-яЁё]+'
    r')'
    r')\b'
)


def normalize_text(text: str) -> str:
    """Базовая нормализация: lower + ё→е + схлопывание пробелов."""
    if not text:
        return ''
    normalized = text.lower().replace('ё', 'е')
    return ' '.join(normalized.split())


def normalize_code(text: str) -> str:
    """
    Нормализация кода: lower, ё→е, удаление разделителей,
    гомоглифы кириллицы → латиница.
    Пример: "ИУЭ-1" → "иyэ1", "ВК 500" → "bk500"
    """
    if not text:
        return ''
    text = normalize_text(text)
    text = re.sub(r'[-\s.]+', '', text)
    return ''.join(HOMOGLYPH_CYR_TO_LAT.get(ch, ch) for ch in text)


def extract_codes_from_title(title: str) -> list[str]:
    """Извлекает все буквенно-цифровые коды из title в нормализованном виде."""
    if not title:
        return []
    codes: list[str] = []
    seen: set[str] = set()
    for raw_code in CODE_PATTERN.findall(title):
        code = normalize_code(raw_code)
        if code and code not in seen:
            seen.add(code)
            codes.append(code)
    return codes


def extract_normalized_code_from_query(query: str) -> str | None:
    """Возвращает нормализованный код из запроса или None.

    В отличие от extract_code_from_query сохраняет порядок букв и цифр
    (важно для кодов вида "500D" и "ab12cd").
    """
    q = normalize_text(query).strip()
    if not q:
        return None

    tokens = q.split()
    if len(tokens) > 2:
        return None

    compact = re.sub(r'[-\s.]+', '', q)
    if not re.fullmatch(r'[a-zа-я0-9]+', compact):
        return None
    if not re.search(r'[a-zа-я]', compact) or not re.search(r'\d', compact):
        return None
    return normalize_code(compact)


def extract_code_from_query(query: str) -> tuple[str, str] | None:
    """
    Если запрос похож на код (есть и буквы, и цифры),
    возвращает (буквы_латиницей, цифры) в нормализованном виде.
    Иначе None.
    """
    q = normalize_text(query)
    if not q:
        return None
    q_compact = re.sub(r'[-\s.]+', '', q)
    letters = re.sub(r'[^a-zа-я]', '', q_compact)
    digits = re.sub(r'[^0-9]', '', q_compact)
    if letters and digits:
        letters_lat = ''.join(HOMOGLYPH_CYR_TO_LAT.get(c, c) for c in letters)
        return letters_lat, digits
    return None
