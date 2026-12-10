import apiClient from './client';

// ── Custom Roles (FR-UM-02) ─────────────────────────────────────────────────

export interface RoleDefinition {
  role_id: string;
  name: string;
  description?: string | null;
  is_system_role: boolean;
  permissions: Record<string, string[]>;
  created_at?: string | null;
}

export const getRoles = async (): Promise<RoleDefinition[]> => {
  const { data } = await apiClient.get('/roles');
  return data;
};

export const createCustomRole = async (payload: {
  name: string;
  description?: string;
  permissions: Record<string, string[]>;
}): Promise<RoleDefinition> => {
  const { data } = await apiClient.post('/roles', payload);
  return data;
};

export const deleteCustomRole = async (roleId: string): Promise<void> => {
  await apiClient.delete(`/roles/${roleId}`);
};

// ── Tenants & Settings (FR-UM-03) ───────────────────────────────────────────

export interface Tenant {
  tenant_id: string;
  name: string;
  slug: string;
  plan: string;
  status: string;
  max_vehicles: number;
  created_at: string;
}

export interface SystemSettings {
  sla_hours: number;
  compliance_alert_days: number;
  maintenance_alert_days: number;
  tco_disposal_threshold_pct: number;
  enable_email_alerts: boolean;
  enable_sms_alerts: boolean;
  enable_push_alerts: boolean;
}

export const getTenants = async (): Promise<Tenant[]> => {
  const { data } = await apiClient.get('/tenants');
  return data;
};

export const createTenant = async (payload: {
  name: string;
  slug: string;
  plan: string;
  max_vehicles: number;
}): Promise<Tenant> => {
  const { data } = await apiClient.post('/tenants', payload);
  return data;
};

export const getSettings = async (): Promise<SystemSettings> => {
  const { data } = await apiClient.get('/settings');
  return data;
};

export const updateSettings = async (payload: Partial<SystemSettings>): Promise<SystemSettings> => {
  const { data } = await apiClient.patch('/settings', payload);
  return data;
};

// ── CSV Bulk Vehicle Import (FR-VA-04) ──────────────────────────────────────

export interface BulkImportResult {
  created_count: number;
  failed_count: number;
  created_ids: string[];
  errors: Array<{ row: number; registration_no: string; error: string }>;
}

export const bulkImportVehicles = async (file: File): Promise<BulkImportResult> => {
  const formData = new FormData();
  formData.append('file', file);
  const { data } = await apiClient.post('/vehicles/bulk-import', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
};

// ── Workflows & SLA Escalation (FR-WF-01, FR-WF-02) ─────────────────────────

export interface WorkflowApproval {
  request_id: string;
  request_type: string;
  entity_id: string;
  requested_by: string;
  status: string;
  sla_deadline?: string | null;
  chain: string[];
  current_step: number;
  current_step_role: string;
  history: Array<{
    step?: number;
    role?: string;
    action?: string;
    remarks?: string;
    at?: string;
  }>;
  created_at: string;
}

export const listWorkflowApprovals = async (statusFilter?: string): Promise<WorkflowApproval[]> => {
  const { data } = await apiClient.get('/workflows/approvals', {
    params: statusFilter ? { status_filter: statusFilter } : undefined,
  });
  return data;
};

export const actOnWorkflowApproval = async (
  requestId: string,
  action: 'Approve' | 'Reject',
  remarks: string
): Promise<WorkflowApproval> => {
  const { data } = await apiClient.post(`/workflows/approvals/${requestId}/action`, {
    action,
    remarks,
  });
  return data;
};

export const checkWorkflowSla = async (): Promise<{ escalated_count: number }> => {
  const { data } = await apiClient.post('/workflows/check-sla');
  return data;
};

// ── TCO Analytics, Fuel Efficiency & CSV Export ─────────────────────────────

export interface FleetTcoVehicle {
  vehicle_id: string;
  registration_no: string;
  vehicle_type: string;
  purchase_cost: number;
  maintenance_cost_ytd: number;
  fuel_cost_ytd: number;
  insurance_cost_ytd: number;
  tco: number;
}

export interface FleetTcoAnalytics {
  vehicle_count: number;
  totals: {
    purchase_cost: number;
    maintenance_cost_ytd: number;
    fuel_cost_ytd: number;
    insurance_cost_ytd: number;
    tco: number;
  };
  vehicles: FleetTcoVehicle[];
}

export interface FuelEfficiencyRow {
  vehicle_id: string;
  registration_no: string;
  total_distance_km: number;
  total_fuel_litres: number;
  total_fuel_cost_inr: number;
  avg_kmpl: number | null;
  total_trips: number;
}

export const getFleetTcoAnalytics = async (): Promise<FleetTcoAnalytics> => {
  const { data } = await apiClient.get('/costs/analytics');
  return data;
};

export const getFuelEfficiencyReport = async (): Promise<FuelEfficiencyRow[]> => {
  const { data } = await apiClient.get('/fuel/report/efficiency');
  return data;
};

export const downloadTcoCsv = async (): Promise<void> => {
  const response = await apiClient.get('/costs/export', { responseType: 'blob' });
  const url = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', 'fleetmx_tco_report.csv');
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
};

// ── Incidents / Accidents ───────────────────────────────────────────────────

export interface IncidentRecord {
  incident_id: string;
  vehicle_id: string;
  driver_id: string;
  trip_id: string | null;
  severity: 'Minor' | 'Moderate' | 'Severe' | 'Critical';
  title: string;
  description: string;
  lat: number | null;
  lng: number | null;
  location_text: string | null;
  photos: string[];
  status: 'Reported' | 'UnderReview' | 'Resolved';
  created_at: string;
}

export const listIncidents = async (): Promise<IncidentRecord[]> => {
  const { data } = await apiClient.get('/incidents');
  return data;
};

export const updateIncidentStatus = async (
  incidentId: string,
  status: 'Reported' | 'UnderReview' | 'Resolved'
): Promise<IncidentRecord> => {
  const { data } = await apiClient.patch(`/incidents/${incidentId}`, { status });
  return data;
};
