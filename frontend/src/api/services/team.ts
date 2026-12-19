import { apiClient } from '../client';
import type { Employee, EmployeeDetail, SmartSearchResponse } from '../../types';
import type { PaginatedResponse } from '../../types/api';

export const teamApi = {
  getAll: (params?: { direction?: number; group?: number; search?: string; page?: number }) =>
    apiClient.get<PaginatedResponse<Employee>>('/employees/', { params }),
  getById: (id: number) =>
    apiClient.get<EmployeeDetail>(`/employees/${id}/`),
  getContacts: () =>
    apiClient.get<Employee[]>('/employees/contacts/'),
  search: (query: string) =>
    apiClient.get<SmartSearchResponse<Employee>>('/employees/search/', { params: { q: query } }),
};