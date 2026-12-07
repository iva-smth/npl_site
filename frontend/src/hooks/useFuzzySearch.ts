// frontend/src/hooks/useFuzzySearch.ts
import { useMemo } from 'react';
import Fuse from 'fuse.js';
import { getSearchVariants } from '../utils/keyboardLayout';

export interface FuzzyKey {
  name: string;
  weight?: number;
}

interface Options<T> {
  items: T[];
  query: string;
  keys: FuzzyKey[];
  threshold?: number; 
}

interface Result<T> {
  results: T[];
  usedQuery: string | null;
  isApproximate: boolean;
  variants: string[];
}

function getValue(item: unknown, path: string): string {
  const value = path.split('.').reduce<unknown>((acc, part) => {
    if (acc && typeof acc === 'object') return (acc as Record<string, unknown>)[part];
    return undefined;
  }, item);
  return typeof value === 'string' ? value : '';
}

export function useFuzzySearch<T>({
  items,
  query,
  keys,
  threshold = 0.5, // <-- ИЗМЕНЕНО: было 0.35, стало 0.5 (более мягкий поиск)
}: Options<T>): Result<T> {
  const fuse = useMemo(
    () =>
      new Fuse(items, {
        keys,
        threshold,
        ignoreLocation: true, // <-- ВАЖНО: искать совпадения в любой части строки, а не только в начале
        includeScore: true,
        minMatchCharLength: 2, // Игнорировать опечатки в 1-буквенных словах, чтобы не было мусора
        isCaseSensitive: false,
      }),
    [items, keys, threshold]
  );

  return useMemo(() => {
    const q = query.trim();
    if (!q) {
      return { results: items, usedQuery: null, isApproximate: false, variants: [] };
    }

    const variants = getSearchVariants(q);

    // 1. Сначала пробуем найти точное или частичное вхождение (без нечёткого алгоритма)
    for (const variant of variants) {
      const needle = variant.toLowerCase();
      const exact = items.filter((item) =>
        keys.some((key) => getValue(item, key.name).toLowerCase().includes(needle))
      );
      if (exact.length > 0) {
        return {
          results: exact,
          usedQuery: variant === q ? null : variant,
          isApproximate: false,
          variants,
        };
      }
    }

    // 2. Если точного нет, включаем нечёткий поиск Fuse.js (для опечаток)
    const seen = new Set<T>();
    const merged: T[] = [];
    let foundVariant: string | null = null;

    for (const variant of variants) {
      const searchResults = fuse.search(variant);
      for (const { item, score } of searchResults) {
        // score в Fuse.js: 0.0 = идеально, 1.0 = ужасно. 
        // Мы уже задали threshold, но можно дополнительно отсечь совсем мусорные совпадения (> 0.6)
        if (score && score > 0.6) continue; 

        if (seen.has(item)) continue;
        seen.add(item);
        merged.push(item);
        if (!foundVariant) foundVariant = variant;
      }
    }

    return {
      results: merged,
      usedQuery: foundVariant && foundVariant !== q ? foundVariant : null,
      isApproximate: merged.length > 0,
      variants,
    };
  }, [items, query, keys, fuse]);
}