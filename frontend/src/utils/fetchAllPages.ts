// frontend/src/utils/fetchAllPages.ts
import type { AxiosResponse } from 'axios';
import type { PaginatedResponse } from '../types/api';

export async function fetchAllPages<T>(
  request: (page: number) => Promise<AxiosResponse<PaginatedResponse<T>>>,
  maxPages = 50
): Promise<T[]> {
  const first = await request(1);
  const items: T[] = [...(first.data.results || [])];
  const total = first.data.count ?? items.length;

  let page = 2;
  while (items.length < total && first.data.next && page <= maxPages) {
    const res = await request(page);
    const chunk = res.data.results || [];
    if (chunk.length === 0) break;
    items.push(...chunk);
    if (!res.data.next) break;
    page += 1;
  }

  return items;
}
