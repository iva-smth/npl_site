// frontend/src/hooks/useSmartSearch.ts
import { useState, useEffect, useRef, useCallback } from 'react';
import type { SmartSearchResponse } from '../types';
import { apiClient } from '../api/client';

interface UseSmartSearchOptions {
  endpoint: string;
  initialQuery?: string;
  debounceMs?: number;
  /** Дополнительные параметры запроса (фильтры, пагинация и т.д.) */
  extraParams?: Record<string, string | number | null | undefined>;
}

interface UseSmartSearchResult<T> {
  data: SmartSearchResponse<T> | null;
  /** Первичная загрузка: запрос идёт, но данных ещё нет */
  loading: boolean;
  /** Любой запрос в процессе, включая фоновое обновление при наличии данных */
  isFetching: boolean;
  error: string | null;
  query: string;
  setQuery: (q: string) => void;
  reset: () => void;
  refetch: () => void;
}

interface CacheEntry<T> {
  data: SmartSearchResponse<T>;
  ts: number;
}

const CACHE_PREFIX = 'npl:search-cache:v1:';
const CACHE_STALE_MS = 30_000;
const CACHE_MAX_AGE_MS = 10 * 60_000;
const MEMORY_CACHE_LIMIT = 100;

const memoryCache = new Map<string, CacheEntry<unknown>>();

type QueryParams = Record<string, string | number | null | undefined>;

function buildParams(query: string, extraParams?: QueryParams): Record<string, string | number> {
  const params: Record<string, string | number> = { q: query };
  if (!extraParams) return params;

  for (const [key, value] of Object.entries(extraParams)) {
    if (value !== null && value !== undefined && value !== '') {
      params[key] = value;
    }
  }
  return params;
}

function buildParamsKey(extraParams?: QueryParams): string {
  if (!extraParams) return '';
  return Object.entries(extraParams)
    .filter(([, value]) => value !== null && value !== undefined && value !== '')
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, value]) => `${key}=${String(value)}`)
    .join('&');
}

function makeCacheKey(endpoint: string, query: string, paramsKey: string): string {
  return `${endpoint}|${query.trim()}|${paramsKey}`;
}

function isCacheUsable<T>(entry: CacheEntry<T>): boolean {
  return Date.now() - entry.ts <= CACHE_MAX_AGE_MS;
}

function readCache<T>(key: string): CacheEntry<T> | null {
  const memoryEntry = memoryCache.get(key) as CacheEntry<T> | undefined;
  if (memoryEntry) {
    if (isCacheUsable(memoryEntry)) return memoryEntry;
    memoryCache.delete(key);
  }

  if (typeof window === 'undefined') return null;

  try {
    const raw = window.sessionStorage.getItem(CACHE_PREFIX + key);
    if (!raw) return null;
    const entry = JSON.parse(raw) as CacheEntry<T>;
    if (!entry || !entry.data || typeof entry.ts !== 'number' || !isCacheUsable(entry)) {
      window.sessionStorage.removeItem(CACHE_PREFIX + key);
      return null;
    }
    memoryCache.set(key, entry as CacheEntry<unknown>);
    return entry;
  } catch {
    return null;
  }
}

function writeCache<T>(key: string, entry: CacheEntry<T>): void {
  memoryCache.set(key, entry as CacheEntry<unknown>);

  if (memoryCache.size > MEMORY_CACHE_LIMIT) {
    const oldestKey = memoryCache.keys().next().value;
    if (oldestKey) memoryCache.delete(oldestKey);
  }

  if (typeof window === 'undefined') return;
  try {
    window.sessionStorage.setItem(CACHE_PREFIX + key, JSON.stringify(entry));
  } catch {
    // Квота sessionStorage может быть исчерпана — не критично
  }
}

export function useSmartSearch<T>({
  endpoint,
  initialQuery = '',
  debounceMs = 350,
  extraParams,
}: UseSmartSearchOptions): UseSmartSearchResult<T> {
  const extraParamsKey = buildParamsKey(extraParams);
  const initialKey = makeCacheKey(endpoint, initialQuery, extraParamsKey);

  // Начальные данные берём из кэша сразу, чтобы при возврате/перезагрузке
  // не показывать заглушку.
  const initialCacheRef = useRef<CacheEntry<T> | null | undefined>(undefined);
  if (initialCacheRef.current === undefined) {
    initialCacheRef.current = readCache<T>(initialKey);
  }
  const initialCache = initialCacheRef.current;
  const initialIsFresh = !!initialCache && Date.now() - initialCache.ts < CACHE_STALE_MS;

  const [query, setQuery] = useState(initialQuery);
  const [data, setData] = useState<SmartSearchResponse<T> | null>(
    initialCache?.data ?? null
  );
  const [isFetching, setIsFetching] = useState(!initialIsFresh);
  const [error, setError] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const extraParamsRef = useRef<QueryParams | undefined>(extraParams);
  extraParamsRef.current = extraParams;
  const queryRef = useRef(query);
  queryRef.current = query;

  const fetchSearch = useCallback(
    async (rawQuery: string, force = false) => {
      const searchQuery = rawQuery.trim();
      const key = makeCacheKey(endpoint, searchQuery, extraParamsKey);
      const cached = readCache<T>(key);

      // Любой новый запрос отменяет предыдущий
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }

      if (cached) {
        setData(cached.data);
        const isFresh = Date.now() - cached.ts < CACHE_STALE_MS;
        if (isFresh && !force) {
          setError(null);
          setIsFetching(false);
          return;
        }
      }

      const controller = new AbortController();
      abortControllerRef.current = controller;

      setIsFetching(true);
      setError(null);

      try {
        const response = await apiClient.get<SmartSearchResponse<T>>(endpoint, {
          params: buildParams(searchQuery, extraParamsRef.current),
          signal: controller.signal,
        });

        const result = response.data;
        writeCache(key, { data: result, ts: Date.now() });
        setData(result);
      } catch (err: any) {
        if (err?.name === 'AbortError' || err?.name === 'CanceledError') {
          return;
        }
        console.error('Ошибка поиска:', err);
        setError('Ошибка поиска. Попробуйте ещё раз.');
        // Важно: не сбрасываем data — старые результаты остаются на экране.
      } finally {
        if (abortControllerRef.current === controller) {
          setIsFetching(false);
        }
      }
    },
    [endpoint, extraParamsKey]
  );

  useEffect(() => {
    setQuery(initialQuery);
  }, [initialQuery]);

  // Debounce: для ввода текста ждём паузу, для фильтров/пустого запроса/
  // первого монтирования запрашиваем сразу.
  const prevQueryRef = useRef(query);
  const prevParamsKeyRef = useRef(extraParamsKey);
  const isFirstRunRef = useRef(true);

  useEffect(() => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }

    const queryChanged = prevQueryRef.current !== query;
    const paramsChanged = prevParamsKeyRef.current !== extraParamsKey;
    const isFirstRun = isFirstRunRef.current;

    isFirstRunRef.current = false;
    prevQueryRef.current = query;
    prevParamsKeyRef.current = extraParamsKey;

    if (queryChanged || paramsChanged) {
      setError(null);
    }

    const delay =
      isFirstRun || !queryChanged || query.trim() === '' ? 0 : debounceMs;

    timeoutRef.current = setTimeout(() => {
      fetchSearch(query);
    }, delay);

    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [query, debounceMs, extraParamsKey, fetchSearch]);

  useEffect(() => {
    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };
  }, []);

  const refetch = useCallback(() => {
    fetchSearch(queryRef.current, true);
  }, [fetchSearch]);

  const reset = useCallback(() => {
    setQuery('');
    setError(null);
  }, []);

  return {
    data,
    loading: isFetching && data === null,
    isFetching,
    error,
    query,
    setQuery,
    reset,
    refetch,
  };
}
