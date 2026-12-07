// frontend/src/utils/keyboardLayout.ts

export type LayoutId = 'en' | 'ru';

const SCRIPTS: Record<LayoutId, RegExp> = {
  en: /[a-z]/i,
  ru: /[а-яё]/i,
};

const LAYOUT_PAIRS: Array<{ from: LayoutId; to: LayoutId; map: Record<string, string> }> = [
  {
    from: 'en',
    to: 'ru',
    map: {
      q: 'й', w: 'ц', e: 'у', r: 'к', t: 'е', y: 'н', u: 'г', i: 'ш', o: 'щ', p: 'з',
      '[': 'х', ']': 'ъ',
      a: 'ф', s: 'ы', d: 'в', f: 'а', g: 'п', h: 'р', j: 'о', k: 'л', l: 'д',
      ';': 'ж', "'": 'э',
      z: 'я', x: 'ч', c: 'с', v: 'м', b: 'и', n: 'т', m: 'ь',
      ',': 'б', '.': 'ю',
      '`': 'ё',
    },
  },
];

const REGISTRY = new Map<string, Record<string, string>>();

for (const { from, to, map } of LAYOUT_PAIRS) {
  REGISTRY.set(`${from}->${to}`, map);
  REGISTRY.set(`${to}->${from}`, Object.fromEntries(Object.entries(map).map(([k, v]) => [v, k])));
}

const LAYOUT_IDS = Object.keys(SCRIPTS) as LayoutId[];

export function convertLayout(text: string, from: LayoutId, to: LayoutId): string {
  const map = REGISTRY.get(`${from}->${to}`);
  if (!map) return text;

  let result = '';
  for (const char of text) {
    const lower = char.toLowerCase();
    const mapped = map[lower];
    if (!mapped) {
      result += char;
      continue;
    }
    result += char === lower ? mapped : mapped.toUpperCase();
  }
  return result;
}

export function detectLayout(text: string): LayoutId | null {
  const counts: Record<string, number> = {};
  for (const id of LAYOUT_IDS) {
    counts[id] = 0;
    const re = new RegExp(SCRIPTS[id].source, 'gi');
    counts[id] = (text.match(re) || []).length;
  }

  let best: LayoutId | null = null;
  let bestCount = 0;
  let total = 0;
  for (const id of LAYOUT_IDS) {
    total += counts[id];
    if (counts[id] > bestCount) {
      bestCount = counts[id];
      best = id;
    }
  }
  if (!best || bestCount / total < 0.7) return null;
  return best;
}

/**
 * УМНАЯ генерация вариантов поиска.
 * Разбивает запрос на слова и генерирует комбинации, чтобы обработать
 * случаи, когда пользователь забыл переключить раскладку только в одном слове.
 */
export function getSearchVariants(query: string): string[] {
  const q = query.trim();
  if (!q) return [];

  const variants = new Set<string>([q]);
  const words = q.split(/\s+/);

  // Защита от комбинаторного взрыва: если слов слишком много, используем старую логику
  if (words.length > 5) {
    const source = detectLayout(q);
    if (source) {
      const target = source === 'ru' ? 'en' : 'ru';
      variants.add(convertLayout(q, source, target));
    }
    return [...variants];
  }

  // Для каждого слова создаем массив: [оригинал, (возможно) конвертированный]
  const wordVariants: string[][] = words.map((word) => {
    const hasCyrillic = /[а-яё]/i.test(word);
    const hasLatin = /[a-z]/i.test(word);
    const hasDigits = /\d/.test(word);

    // Если есть цифры или смешанные алфавиты (например, "DPO70000" или "Техника24"), не трогаем слово
    if (hasDigits || (hasCyrillic && hasLatin)) {
      return [word];
    }

    // Конвертируем слово, если оно целиком на одном алфавите
    const converted = hasCyrillic
      ? convertLayout(word, 'ru', 'en')
      : hasLatin
      ? convertLayout(word, 'en', 'ru')
      : word;

    // Добавляем конвертированный вариант только если он отличается от оригинала
    if (converted && converted !== word) {
      return [word, converted];
    }
    
    return [word];
  });

  // Генерируем декартово произведение (все возможные комбинации слов)
  function generateCombinations(arr: string[][], index: number, current: string[]): void {
    // Жесткое ограничение на количество вариантов для производительности
    if (variants.size >= 16) return;

    if (index === arr.length) {
      variants.add(current.join(' '));
      return;
    }

    for (const option of arr[index]) {
      generateCombinations(arr, index + 1, [...current, option]);
    }
  }

  generateCombinations(wordVariants, 0, []);

  return [...variants];
}