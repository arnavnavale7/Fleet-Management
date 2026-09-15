import apiClient from './client';

export interface Vehicle {
  vehicle_id: string;
  registration_no: string;
  make: string | null;
  model: string | null;
  year: number | null;
  vehicle_type: string;
  fuel_type: string;
  odometer_reading_current: number;
  status: string;
  purchase_cost: number | null;
}

export interface VehicleListResponse {
  total: number;
  vehicles: Vehicle[];
}

export interface GetVehiclesParams {
  skip?: number;
  limit?: number;
  registration_no?: string;
  fuel_type?: string;
  vehicle_type?: string;
  status?: string;
  search?: string;
}

export const getVehicles = async (params?: GetVehiclesParams): Promise<VehicleListResponse> => {
  const response = await apiClient.get('/vehicles', { params });
  return response.data;
};

export interface CreateVehiclePayload {
  registration_no: string;
  make?: string;
  model?: string;
  year?: number;
  vehicle_type: string;
  fuel_type: string;
  purchase_cost?: number;
}

export const createVehicle = async (data: CreateVehiclePayload): Promise<Vehicle> => {
  const response = await apiClient.post('/vehicles', data);
  return response.data;
};
