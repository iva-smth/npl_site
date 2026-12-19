# core/search/normalizer.py
"""
Нормализация текста для поиска:
- приведение к нижнему регистру
- замена ё → е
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

# Паттерн для извлечения буквенно-цифрового кода из title
# Примеры: "ИУЭ-1", "ГВИ-500", "DPO70000", "ВК-500", "TMH 261"
CODE_PATTERN = re.compile(
    r'\b'
    r'([A-Za-zА-Яа-яЁё]{1,10})'       # буквенная часть
    r'[\s\-]*'                          # разделитель (опционально)
    r'(\d+(?:[.\-]\d+)*)'              # цифровая часть
    r'\b'
)


def normalize_text(text: str) -> str:
    """Базовая нормализация: lower + ё→е"""
    if not text:
        return ''
    return text.lower().replace('ё', 'е')


def normalize_code(text: str) -> str:
    """
    Нормализация кода: lower, ё→е, удаление разделителей,
    гомоглифы кириллицы → латиница.
    Пример: "ИУЭ-1" → "iue1", "ВК 500" → "vk500"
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
    return [normalize_code(m[0] + m[1]) for m in CODE_PATTERN.findall(title)]


def extract_code_from_query(query: str) -> tuple[str, str] | None:
    """
    Если запрос похож на код (есть и буквы, и цифры),
    возвращает (буквы_латиницей, цифры) в нормализованном виде.
    Иначе None.
    """
    q = normalize_text(query).strip()
    q_compact = re.sub(r'[-\s.]+', '', q)
    letters = re.sub(r'[^a-zа-я]', '', q_compact)
    digits = re.sub(r'[^0-9]', '', q_compact)
    if letters and digits:
        letters_lat = ''.join(HOMOGLYPH_CYR_TO_LAT.get(c, c) for c in letters)
        return letters_lat, digits
    return None