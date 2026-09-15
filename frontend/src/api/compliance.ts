import apiClient from './client';

export interface ComplianceRecord {
  compliance_id: string;
  vehicle_id: string;
  registration_expiry: string | null;
  emission_expiry: string | null;
  insurance_expiry: string | null;
  insurance_provider: string | null;
  policy_number: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ComplianceListResponse {
  total: number;
  records: ComplianceRecord[];
}

export interface ComplianceAlert {
  entity_type: string;
  entity_id: string;
  identifier: string;
  compliance_item: string;
  expiry_date: string;
  days_remaining: number;
  status: string;
}

export interface ComplianceAlertsResponse {
  alerts: ComplianceAlert[];
}

export interface UpsertCompliancePayload {
  vehicle_id: string;
  registration_expiry?: string;
  emission_expiry?: string;
  insurance_expiry?: string;
  insurance_provider?: string;
  policy_number?: string;
}

export const getComplianceRecords = async (): Promise<ComplianceListResponse> => {
  const response = await apiClient.get('/compliance');
  return response.data;
};

export const getComplianceAlerts = async (): Promise<ComplianceAlertsResponse> => {
  const response = await apiClient.get('/compliance/alerts');
  return response.data;
};

export const upsertCompliance = async (data: UpsertCompliancePayload): Promise<ComplianceRecord> => {
  const { vehicle_id, ...payload } = data;
  const response = await apiClient.put(`/compliance/vehicles/${vehicle_id}`, payload);
  return response.data;
};

export const getComplianceVehicle = async (vehicleId: string): Promise<ComplianceRecord> => {
  const response = await apiClient.get(`/compliance/vehicles/${vehicleId}`);
  return response.data;
};
