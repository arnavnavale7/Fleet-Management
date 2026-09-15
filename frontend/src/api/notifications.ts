import api from './client';

export interface Notification {
  notification_id: string;
  user_id: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  total_unread: number;
  notifications: Notification[];
}

export const getNotifications = async (params?: { skip?: number; limit?: number }) => {
  const { data } = await api.get<NotificationListResponse>('/notifications', { params });
  return data;
};

export const markNotificationRead = async (id: string) => {
  const { data } = await api.patch<Notification>(`/notifications/${id}/read`);
  return data;
};
