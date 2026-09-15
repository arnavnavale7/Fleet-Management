import React, { useEffect, useState } from 'react';
import { Plus, X, Check } from 'lucide-react';
import {
  getMaintenance,
  getUpcomingMaintenance,
  scheduleMaintenance,
  completeMaintenance,
  type MaintenanceRecord,
} from '../../api/maintenance';
import { getVehicles, type Vehicle } from '../../api/vehicles';
import { useAuth } from '../../context/AuthContext';
import '../shared.css';

function getBadgeClass(status: string) {
  const s = status?.toUpperCase() ?? '';
  if (s.includes('SCHEDULED')) return 'badge-scheduled';
  if (s.includes('COMPLETED')) return 'badge-completed';
  if (s.includes('OVERDUE')) return 'badge-overdue';
  return 'badge-scheduled';
}

export default function MaintenancePage() {
  const { role } = useAuth();
  const [records, setRecords] = useState<MaintenanceRecord[]>([]);
  const [upcoming, setUpcoming] = useState<MaintenanceRecord[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');

  // Schedule modal
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [scheduleForm, setScheduleForm] = useState({
    vehicle_id: '',
    type: 'Service',
    description: '',
    service_provider: '',
    date_scheduled: '',
    interval_km: '',
    interval_days: '',
  });
  const [scheduleError, setScheduleError] = useState('');
  const [scheduleSaving, setScheduleSaving] = useState(false);

  // Complete modal
  const [completingId, setCompletingId] = useState<string | null>(null);
  const [completeForm, setCompleteForm] = useState({ cost: '', date_completed: new Date().toISOString().split('T')[0] });
  const [completeError, setCompleteError] = useState('');
  const [completeSaving, setCompleteSaving] = useState(false);

  const canWrite = role === 'Admin' || role === 'SuperAdmin';

  const fetchData = async () => {
    setLoading(true);
    try {
      const [hist, upcom, veh] = await Promise.all([
        getMaintenance({ status: statusFilter || undefined, limit: 100 }),
        getUpcomingMaintenance(),
        getVehicles({ limit: 200 }),
      ]);
      setRecords(hist.records);
      setUpcoming(upcom.records);
      setVehicles(veh.vehicles);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [statusFilter]);

  const regNo = (vehicleId: string) =>
    vehicles.find(v => v.vehicle_id === vehicleId)?.registration_no ?? vehicleId.slice(0, 8);

  const handleSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    setScheduleError('');
    if (!scheduleForm.vehicle_id) { setScheduleError('Please select a vehicle.'); return; }
    if (!scheduleForm.date_scheduled && !scheduleForm.interval_km && !scheduleForm.interval_days) {
      setScheduleError('Provide at least a scheduled date, interval km, or interval days.');
      return;
    }
    setScheduleSaving(true);
    try {
      await scheduleMaintenance({
        vehicle_id: scheduleForm.vehicle_id,
        type: scheduleForm.type,
        description: scheduleForm.description || undefined,
        service_provider: scheduleForm.service_provider || undefined,
        date_scheduled: scheduleForm.date_scheduled || undefined,
        interval_km: scheduleForm.interval_km ? Number(scheduleForm.interval_km) : undefined,
        interval_days: scheduleForm.interval_days ? Number(scheduleForm.interval_days) : undefined,
      });
      setShowScheduleModal(false);
      fetchData();
    } catch (err: any) {
      setScheduleError(err.response?.data?.detail || 'Failed to schedule maintenance.');
    } finally {
      setScheduleSaving(false);
    }
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!completingId) return;
    setCompleteError('');
    if (!completeForm.cost || !completeForm.date_completed) {
      setCompleteError('Cost and completion date are required.');
      return;
    }
    setCompleteSaving(true);
    try {
      await completeMaintenance(completingId, {
        cost: Number(completeForm.cost),
        date_completed: completeForm.date_completed,
      });
      setCompletingId(null);
      fetchData();
    } catch (err: any) {
      setCompleteError(err.response?.data?.detail || 'Failed to complete maintenance.');
    } finally {
      setCompleteSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Maintenance</h1>
        {canWrite && (
          <button className="primary-btn" onClick={() => { setScheduleError(''); setScheduleForm({ vehicle_id: '', type: 'Service', description: '', service_provider: '', date_scheduled: '', interval_km: '', interval_days: '' }); setShowScheduleModal(true); }}>
            <Plus size={18} /> Schedule Maintenance
          </button>
        )}
      </div>

      {/* Upcoming reminder widget */}
      {!loading && upcoming.length > 0 && (
        <div className="alert-banner-container" style={{ marginBottom: '2rem' }}>
          <div className="alert-banner warning">
            <span><strong>{upcoming.length} upcoming</strong> maintenance event(s) due within the next 30 days.</span>
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="filter-bar">
        <select className="filter-select" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="Scheduled">Scheduled</option>
          <option value="Completed">Completed</option>
          <option value="Overdue">Overdue</option>
        </select>
      </div>

      <div className="data-table-container">
        <table className="data-table">
          <thead>
            <tr>
              <th>Vehicle</th>
              <th>Type</th>
              <th>Scheduled Date</th>
              <th>Next Due</th>
              <th>Cost (₹)</th>
              <th>Status</th>
              {canWrite && <th>Action</th>}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={7} style={{ textAlign: 'center', padding: '2rem' }}>Loading...</td></tr>
            ) : records.length === 0 ? (
              <tr><td colSpan={7} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No maintenance records found.</td></tr>
            ) : records.map(r => (
              <tr key={r.maintenance_id}>
                <td style={{ fontWeight: 600 }}>{regNo(r.vehicle_id)}</td>
                <td>{r.type}</td>
                <td>{r.date_scheduled ?? '—'}</td>
                <td>{r.next_due_date ?? (r.next_due_mileage ? `${r.next_due_mileage.toLocaleString()} km` : '—')}</td>
                <td>{r.cost != null ? `₹${r.cost.toLocaleString()}` : '—'}</td>
                <td>
                  <span className={`status-badge ${getBadgeClass(r.status)}`}>{r.status}</span>
                </td>
                {canWrite && (
                  <td>
                    {!r.status?.toUpperCase().includes('COMPLETED') && (
                      <button className="action-btn success" onClick={() => { setCompleteError(''); setCompleteForm({ cost: '', date_completed: new Date().toISOString().split('T')[0] }); setCompletingId(r.maintenance_id); }}>
                        <Check size={14} /> Mark Done
                      </button>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Schedule Modal */}
      {showScheduleModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Schedule Maintenance</h3>
              <button className="close-btn" onClick={() => setShowScheduleModal(false)}><X size={22} /></button>
            </div>
            {scheduleError && <div className="error-banner">{scheduleError}</div>}
            <form onSubmit={handleSchedule}>
              <div className="form-group">
                <label>Vehicle *</label>
                <select required value={scheduleForm.vehicle_id} onChange={e => setScheduleForm({ ...scheduleForm, vehicle_id: e.target.value })}>
                  <option value="">Select vehicle...</option>
                  {vehicles.map(v => <option key={v.vehicle_id} value={v.vehicle_id}>{v.registration_no}</option>)}
                </select>
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Type *</label>
                  <select value={scheduleForm.type} onChange={e => setScheduleForm({ ...scheduleForm, type: e.target.value })}>
                    <option>Service</option>
                    <option>Repair</option>
                    <option>Inspection</option>
                    <option>TyreChange</option>
                    <option>BatteryCheck</option>
                    <option>Other</option>
                  </select>
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Scheduled Date</label>
                  <input type="date" value={scheduleForm.date_scheduled} onChange={e => setScheduleForm({ ...scheduleForm, date_scheduled: e.target.value })} />
                </div>
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Interval (km)</label>
                  <input type="number" placeholder="e.g. 5000" value={scheduleForm.interval_km} onChange={e => setScheduleForm({ ...scheduleForm, interval_km: e.target.value })} />
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Interval (days)</label>
                  <input type="number" placeholder="e.g. 90" value={scheduleForm.interval_days} onChange={e => setScheduleForm({ ...scheduleForm, interval_days: e.target.value })} />
                </div>
              </div>
              <div className="form-group">
                <label>Service Provider</label>
                <input type="text" placeholder="e.g. Tata Motors ASC" value={scheduleForm.service_provider} onChange={e => setScheduleForm({ ...scheduleForm, service_provider: e.target.value })} />
              </div>
              <div className="form-group">
                <label>Description</label>
                <input type="text" value={scheduleForm.description} onChange={e => setScheduleForm({ ...scheduleForm, description: e.target.value })} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowScheduleModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn" disabled={scheduleSaving}>{scheduleSaving ? 'Saving...' : 'Schedule'}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Complete Modal */}
      {completingId && (
        <div className="modal-overlay">
          <div className="modal-content" style={{ maxWidth: '400px' }}>
            <div className="modal-header">
              <h3>Mark as Completed</h3>
              <button className="close-btn" onClick={() => setCompletingId(null)}><X size={22} /></button>
            </div>
            {completeError && <div className="error-banner">{completeError}</div>}
            <form onSubmit={handleComplete}>
              <div className="form-group">
                <label>Completion Date *</label>
                <input type="date" required value={completeForm.date_completed} onChange={e => setCompleteForm({ ...completeForm, date_completed: e.target.value })} />
              </div>
              <div className="form-group">
                <label>Total Cost (₹) *</label>
                <input type="number" required min="0" placeholder="e.g. 5000" value={completeForm.cost} onChange={e => setCompleteForm({ ...completeForm, cost: e.target.value })} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setCompletingId(null)}>Cancel</button>
                <button type="submit" className="primary-btn" disabled={completeSaving}>{completeSaving ? 'Saving...' : 'Confirm'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
