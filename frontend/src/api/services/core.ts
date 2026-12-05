// frontend/src/api/services/core.ts

import { apiClient } from '../client';
import type { HomeData, FeedbackData } from '../../types';

export const coreApi = {
  getHomeData: () =>
    apiClient.get<HomeData>('/home/'),
  
  // НОВЫЙ МЕТОД
  sendFeedback: (data: FeedbackData) =>
    apiClient.post<{ message: string }>('/feedback/', data),
};