import apiClient from './client';

export interface MaintenanceRecord {
  maintenance_id: string;
  vehicle_id: string;
  type: string;
  description: string | null;
  service_provider: string | null;
  date_scheduled: string | null;
  date_completed: string | null;
  interval_km: number | null;
  interval_days: number | null;
  cost: number | null;
  status: string;
  next_due_mileage: number | null;
  next_due_date: string | null;
  created_at: string;
}

export interface MaintenanceListResponse {
  total: number;
  records: MaintenanceRecord[];
}

export interface ScheduleMaintenancePayload {
  vehicle_id: string;
  type: string;
  description?: string;
  service_provider?: string;
  date_scheduled?: string;
  interval_km?: number;
  interval_days?: number;
}

export interface CompleteMaintenancePayload {
  cost: number;
  date_completed: string;
  service_provider?: string;
  description?: string;
}

export const getMaintenance = async (params?: {
  vehicle_id?: string;
  status?: string;
  skip?: number;
  limit?: number;
}): Promise<MaintenanceListResponse> => {
  const response = await apiClient.get('/maintenance', { params });
  return response.data;
};

export const getUpcomingMaintenance = async (): Promise<MaintenanceListResponse> => {
  const response = await apiClient.get('/maintenance/upcoming');
  return response.data;
};

export const scheduleMaintenance = async (data: ScheduleMaintenancePayload): Promise<MaintenanceRecord> => {
  const response = await apiClient.post('/maintenance', data);
  return response.data;
};

export const completeMaintenance = async (id: string, data: CompleteMaintenancePayload): Promise<MaintenanceRecord> => {
  const response = await apiClient.post(`/maintenance/${id}/complete`, data);
  return response.data;
};
