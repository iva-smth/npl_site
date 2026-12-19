// frontend/src/api/services/publications.ts
import { apiClient } from '../client';
import type { PublicationList, PublicationDetail, PublicationFilters, SmartSearchResponse } from '../../types';
import type { PaginatedResponse } from '../../types/api';

export const publicationsApi = {
  getAll: (params?: PublicationFilters) =>
    apiClient.get<PaginatedResponse<PublicationList>>('/publications/', { params }),
  getBySlug: (slug: string) =>
    apiClient.get<PublicationDetail>(`/publications/${slug}/`),
  getYears: () =>
    apiClient.get<number[]>('/publications/years/'),
  search: (query: string) =>
    apiClient.get<SmartSearchResponse<PublicationList>>('/publications/search/', { params: { q: query } }),
};