# core/search/layout.py
"""
Конвертер раскладки клавиатуры (перенос с фронта keyboardLayout.ts).
Поддерживает:
- полную конвертацию строки
- определение направления конвертации
- умную генерацию вариантов (с разбиением на слова)
"""
import re

LAYOUT_MAP_EN_TO_RU = {
    'q': 'й', 'w': 'ц', 'e': 'у', 'r': 'к', 't': 'е', 'y': 'н',
    'u': 'г', 'i': 'ш', 'o': 'щ', 'p': 'з',
    '[': 'х', ']': 'ъ',
    'a': 'ф', 's': 'ы', 'd': 'в', 'f': 'а', 'g': 'п', 'h': 'р',
    'j': 'о', 'k': 'л', 'l': 'д',
    ';': 'ж', "'": 'э',
    'z': 'я', 'x': 'ч', 'c': 'с', 'v': 'м', 'b': 'и', 'n': 'т',
    'm': 'ь', ',': 'б', '.': 'ю', '`': 'ё',
}
LAYOUT_MAP_RU_TO_EN = {v: k for k, v in LAYOUT_MAP_EN_TO_RU.items()}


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

    result = []
    for ch in text:
        lower = ch.lower()
        mapped = mapping.get(lower)
        if mapped:
            result.append(mapped.upper() if ch.isupper() else mapped)
        else:
            result.append(ch)
    return ''.join(result)


def detect_layout_direction(text: str) -> str | None:
    """Определяет направление конвертации по преобладающему алфавиту."""
    has_latin = bool(re.search(r'[a-zA-Z]', text))
    has_cyrillic = bool(re.search(r'[а-яА-ЯёЁ]', text))

    if has_latin and not has_cyrillic:
        return 'en->ru'
    if has_cyrillic and not has_latin:
        return 'ru->en'
    return None


def get_layout_variants(query: str, max_variants: int = 8) -> list[str]:
    """
    Умная генерация вариантов раскладки.
    Разбивает запрос на слова и генерирует комбинации,
    чтобы обработать случаи, когда раскладка забыта только в одном слове.
    """
    q = query.strip()
    if not q:
        return []

    variants: set[str] = {q}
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

    # Декартово произведение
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