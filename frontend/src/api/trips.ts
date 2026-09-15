import apiClient from './client';

export interface TripRecord {
  trip_id: string;
  vehicle_id: string;
  driver_id: string;
  start_odometer: number;
  end_odometer: number;
  distance_km: number;
  gps_distance_km: number | null;
  start_time: string | null;
  end_time: string | null;
  purpose: string | null;
  status: string;
  anomaly_flag: string | null;
  created_at: string;
}

export interface TripListResponse {
  total: number;
  trips: TripRecord[];
}

export interface CreateTripPayload {
  vehicle_id: string;
  start_odometer: number;
  end_odometer: number;
  gps_distance_km?: number;
  purpose?: string;
  start_time?: string;
  end_time?: string;
}

export const getTrips = async (params?: {
  vehicle_id?: string;
  driver_id?: string;
  skip?: number;
  limit?: number;
}): Promise<TripListResponse> => {
  const response = await apiClient.get('/trips', { params });
  return response.data;
};

export const createTrip = async (data: CreateTripPayload): Promise<TripRecord> => {
  const response = await apiClient.post('/trips', data);
  return response.data;
};
