// frontend/src/hooks/useSmartSearch.ts
import { useState, useEffect, useRef, useCallback } from 'react';
import type { SmartSearchResponse } from '../types';
import { apiClient } from '../api/client';

interface UseSmartSearchOptions {
  endpoint: string;
  initialQuery?: string;
  debounceMs?: number;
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
}: UseSmartSearchOptions): UseSmartSearchResult<T> {
  const [query, setQuery] = useState(initialQuery);
  const [data, setData] = useState<SmartSearchResponse<T> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const abortControllerRef = useRef<AbortController | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const cacheRef = useRef<Map<string, SmartSearchResponse<T>>>(new Map());

  const fetchSearch = useCallback(
    async (searchQuery: string) => {
      // ✅ ИСПРАВЛЕНО: Убрана блокировка пустого запроса.
      // Теперь при пустой строке запрос уйдёт на бэкенд, 
      // а бэкенд вернёт стандартный пагинированный список.

      // Проверяем кэш (включая пустую строку, чтобы не дергать сервер при очистке)
      const cached = cacheRef.current.get(searchQuery);
      if (cached) {
        setData(cached);
        setLoading(false);
        return;
      }

      // Отменяем предыдущий запрос, если он еще идет
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }

      const controller = new AbortController();
      abortControllerRef.current = controller;

      setLoading(true);
      setError(null);

      try {
        const response = await apiClient.get<SmartSearchResponse<T>>(endpoint, {
          params: { q: searchQuery }, // Если searchQuery === '', придет ?q=
          signal: controller.signal,
        });

        const result = response.data;
        cacheRef.current.set(searchQuery, result);
        setData(result);
      } catch (err: any) {
        if (err.name === 'AbortError' || err.name === 'CanceledError') {
          return;
        }
        console.error('Ошибка поиска:', err);
        setError('Ошибка поиска. Попробуйте ещё раз.');
      } finally {
        setLoading(false);
      }
    },
    [endpoint]
  );

  // Debounce эффект
  useEffect(() => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }

    // Если строка очистилась, сбрасываем задержку и делаем запрос сразу, 
    // чтобы пользователь сразу увидел полный список
    const delay = query.trim() === '' ? 0 : debounceMs;

    timeoutRef.current = setTimeout(() => {
      fetchSearch(query);
    }, delay);

    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [query, debounceMs, fetchSearch]);

  const reset = useCallback(() => {
    setQuery('');
    setData(null);
    setError(null);
    cacheRef.current.clear();
  }, []);

  return { data, loading, error, query, setQuery, reset };
}