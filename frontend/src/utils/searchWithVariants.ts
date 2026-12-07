// frontend/src/utils/searchWithVariants.ts
import type { AxiosResponse } from 'axios';
import type { PaginatedResponse } from '../types/api';
import { getSearchVariants } from './keyboardLayout';

interface SearchResult<T> {
  data: PaginatedResponse<T>;
  /** Вариант раскладки, который дал результат (null — если исходный или ничего не нашли) */
  usedQuery: string | null;
}

export async function searchWithVariants<T>(
  query: string,
  fetcher: (search: string | undefined) => Promise<AxiosResponse<PaginatedResponse<T>>>
): Promise<SearchResult<T>> {
  const variants = getSearchVariants(query);

  if (variants.length === 0) {
    const res = await fetcher(undefined);
    return { data: res.data, usedQuery: null };
  }

  let fallback: PaginatedResponse<T> | null = null;

  for (const variant of variants) {
    const res = await fetcher(variant);
    if ((res.data.results || []).length > 0) {
      return { data: res.data, usedQuery: variant === query.trim() ? null : variant };
    }
    if (!fallback) fallback = res.data;
  }

  return { data: fallback as PaginatedResponse<T>, usedQuery: null };
}
