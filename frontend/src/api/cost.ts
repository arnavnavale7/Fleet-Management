import apiClient from './client';

export interface VehicleCost {
  cost_id: string;
  vehicle_id: string;
  purchase_cost: number;
  maintenance_cost_ytd: number;
  insurance_cost_ytd: number;
  fuel_cost_ytd: number;
  disposal_value: number;
  tco: number;
  last_updated: string;
}

export interface ThresholdAlert {
  vehicle_id: string;
  registration_no: string;
  purchase_cost: number;
  cumulative_cost: number;
  threshold_exceeded_percent: number;
}

export const getVehicleCost = async (vehicle_id: string): Promise<VehicleCost> => {
  const response = await apiClient.get(`/costs/vehicles/${vehicle_id}`);
  return response.data;
};

export const getDisposalThresholdAlerts = async (threshold?: number): Promise<ThresholdAlert[]> => {
  const params = threshold !== undefined ? { threshold } : {};
  const response = await apiClient.get('/costs/alerts/disposal-threshold', { params });
  return response.data;
};
