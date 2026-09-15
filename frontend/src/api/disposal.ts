import apiClient from './client';

export interface DisposalRecord {
  disposal_id: string;
  vehicle_id: string;
  requested_by: string;
  reason: string;
  threshold_exceeded: boolean;
  status: string; // 'PendingApproval', 'Approved', 'Rejected'
  approved_by: string | null;
  disposal_method: string | null;
  sale_value: number | null;
  created_at: string;
}

export interface DisposalListResponse {
  total: number;
  disposals: DisposalRecord[];
}

export const listDisposals = async (params?: { status?: string; skip?: number; limit?: number }): Promise<DisposalListResponse> => {
  const response = await apiClient.get('/disposals', { params });
  return response.data;
};

export const requestDisposal = async (vehicle_id: string, reason: string): Promise<DisposalRecord> => {
  const response = await apiClient.post(`/disposals/${vehicle_id}/request`, { reason });
  return response.data;
};

export const reviewDisposal = async (disposal_id: string, payload: { status: string; remarks: string }): Promise<DisposalRecord> => {
  const response = await apiClient.post(`/disposals/${disposal_id}/approve`, payload);
  return response.data;
};

export const finalizeDisposal = async (disposal_id: string, payload: { disposal_method: string; sale_value: number }): Promise<DisposalRecord> => {
  const response = await apiClient.post(`/disposals/${disposal_id}/finalize`, payload);
  return response.data;
};
