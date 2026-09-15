import apiClient from './client';

export interface AuditLogEntry {
  audit_log_id: string;
  actor_user_id: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  before_state: Record<string, any> | null;
  after_state: Record<string, any> | null;
  ip_address: string | null;
  remarks: string | null;
  timestamp: string;
}

export interface AuditLogListResponse {
  total: number;
  logs: AuditLogEntry[];
}

export interface AuditLogParams {
  actor_user_id?: string;
  entity_type?: string;
  entity_id?: string;
  action?: string;
  skip?: number;
  limit?: number;
}

export const getAuditLogs = async (params?: AuditLogParams): Promise<AuditLogListResponse> => {
  const response = await apiClient.get('/audit-logs', { params });
  return response.data;
};
