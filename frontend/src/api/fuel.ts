import apiClient from './client';

export interface FuelRecord {
  fuel_id: string;
  vehicle_id: string;
  driver_id: string;
  trip_id: string | null;
  quantity_litres: number;
  unit_cost: number;
  total_cost: number;
  date: string;
  fuel_station: string | null;
  status: string;
  anomaly_flag: string | null;
  rejection_reason: string | null;
  created_at: string;
}

export interface FuelListResponse {
  total: number;
  fuel_entries: FuelRecord[];
}

export interface CreateFuelPayload {
  vehicle_id: string;
  quantity_litres: number;
  unit_cost: number;
  total_cost: number;
  date: string;
  fuel_station?: string;
  trip_id?: string;
}

export interface FuelApprovalPayload {
  approved: boolean;
  rejection_reason?: string;
}

export const getFuelEntries = async (params?: {
  vehicle_id?: string;
  driver_id?: string;
  status?: string;
  skip?: number;
  limit?: number;
}): Promise<FuelListResponse> => {
  const response = await apiClient.get('/fuel', { params });
  return response.data;
};

export const getPendingFuel = async (params?: { skip?: number; limit?: number }): Promise<FuelListResponse> => {
  const response = await apiClient.get('/fuel/pending', { params });
  return response.data;
};

export const createFuelEntry = async (data: CreateFuelPayload): Promise<FuelRecord> => {
  const response = await apiClient.post('/fuel', data);
  return response.data;
};

export const reviewFuelEntry = async (id: string, data: FuelApprovalPayload): Promise<FuelRecord> => {
  const response = await apiClient.post(`/fuel/${id}/review`, data);
  return response.data;
};
