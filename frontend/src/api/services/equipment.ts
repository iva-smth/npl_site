import { apiClient } from '../client';
import type { Equipment, EquipmentCategory, EquipmentDirectionWithGroups, SmartSearchResponse } from '../../types';

export const equipmentApi = {
    getCategories: () =>
        apiClient.get<EquipmentCategory[]>('/equipment-categories/'),

    getByCategory: (categoryId: number) =>
        apiClient.get(`/equipment/?category=${categoryId}`),

    getBySlug: (slug: string) =>
        apiClient.get<Equipment>(`/equipment/${slug}/`),

    getFilterOptions: () =>
        apiClient.get<EquipmentDirectionWithGroups[]>('/equipment/filter-options/'),

    search: (query: string) =>
    apiClient.get<SmartSearchResponse<Equipment>>('/equipment/search/', { params: { q: query } }),
};