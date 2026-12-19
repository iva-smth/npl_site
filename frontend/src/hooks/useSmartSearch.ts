// frontend/src/hooks/useSmartSearch.ts
import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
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
  loading: boolean;
  error: string | null;
  query: string;
  setQuery: (q: string) => void;
  reset: () => void;
}

export function useSmartSearch<T>({
  endpoint,
  initialQuery = '',
  debounceMs = 300,
  extraParams,
}: UseSmartSearchOptions): UseSmartSearchResult<T> {
  const [query, setQuery] = useState(initialQuery);
  const [data, setData] = useState<SmartSearchResponse<T> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const cacheRef = useRef<Map<string, SmartSearchResponse<T>>>(new Map());

  // Сериализуем extraParams для использования в зависимостях
  const extraParamsKey = useMemo(
    () => JSON.stringify(extraParams || {}),
    [extraParams]
  );

  const fetchSearch = useCallback(
    async (searchQuery: string) => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }

      // Проверяем кэш (включая пустую строку)
      const cacheKey = `${searchQuery}|${extraParamsKey}`;
      const cached = cacheRef.current.get(cacheKey);
      if (cached) {
        setData(cached);
        setLoading(false);
        return;
      }

      const controller = new AbortController();
      abortControllerRef.current = controller;

      setLoading(true);
      setError(null);

      try {
        // Формируем параметры запроса
        const params: Record<string, any> = { q: searchQuery };
        if (extraParams) {
          Object.entries(extraParams).forEach(([key, value]) => {
            if (value !== null && value !== undefined && value !== '') {
              params[key] = value;
            }
          });
        }

        const response = await apiClient.get<SmartSearchResponse<T>>(endpoint, {
          params,
          signal: controller.signal,
        });

        const result = response.data;
        cacheRef.current.set(cacheKey, result);
        setData(result);
      } catch (err: any) {
        if (err.name === 'AbortError' || err.name === 'CanceledError') {
          return;
        }
        console.error('Ошибка поиска:', err);
        setError('Ошибка поиска. Попробуйте ещё раз.');
        setData(null);
      } finally {
        if (abortControllerRef.current === controller) {
          setLoading(false);
        }
      }
    },
    [endpoint, extraParamsKey]
  );

  useEffect(() => {
    setQuery(initialQuery);
  }, [initialQuery]);

  // Debounce
  useEffect(() => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }

    // Если строка очистилась или изменились extraParams, делаем запрос сразу
    const delay = query.trim() === '' ? 0 : debounceMs;

    timeoutRef.current = setTimeout(() => {
      fetchSearch(query);
    }, delay);

    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [query, debounceMs, fetchSearch, extraParamsKey]);

  const reset = useCallback(() => {
    setQuery('');
    setData(null);
    setError(null);
    cacheRef.current.clear();
  }, []);

  return { data, loading, error, query, setQuery, reset };
}