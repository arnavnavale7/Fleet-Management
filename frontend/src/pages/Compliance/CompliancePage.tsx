import React, { useEffect, useState } from 'react';
import { AlertTriangle, Plus, X } from 'lucide-react';
import {
  getComplianceAlerts,
  getComplianceVehicle,
  upsertCompliance,
  type ComplianceRecord,
  type ComplianceAlert,
} from '../../api/compliance';
import { getVehicles, type Vehicle } from '../../api/vehicles';
import { useAuth } from '../../context/AuthContext';
import '../shared.css';

function daysLabel(days: number): string {
  if (days < 0) return `Expired ${Math.abs(days)}d ago`;
  if (days === 0) return 'Expires today';
  return `in ${days}d`;
}

export default function CompliancePage() {
  const { role } = useAuth();
  const [alerts, setAlerts] = useState<ComplianceAlert[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);

  const [form, setForm] = useState({
    vehicle_id: '',
    registration_expiry: '',
    emission_expiry: '',
    insurance_expiry: '',
    insurance_provider: '',
    policy_number: '',
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  const canEdit = role === 'Admin' || role === 'SuperAdmin';

  const fetchData = async () => {
    setLoading(true);
    try {
      const [alrt, veh] = await Promise.all([
        getComplianceAlerts(),
        getVehicles({ limit: 200 }),
      ]);
      setAlerts(alrt.alerts);
      setVehicles(veh.vehicles);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const expired = alerts.filter(a => a.days_remaining < 0);
  const expiring = alerts.filter(a => a.days_remaining >= 0);

  const openModal = () => {
    setForm({ vehicle_id: '', registration_expiry: '', emission_expiry: '', insurance_expiry: '', insurance_provider: '', policy_number: '' });
    setFormError('');
    setShowModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.vehicle_id) { setFormError('Please select a vehicle.'); return; }
    setSaving(true);
    setFormError('');
    try {
      await upsertCompliance({
        vehicle_id: form.vehicle_id,
        registration_expiry: form.registration_expiry || undefined,
        emission_expiry: form.emission_expiry || undefined,
        insurance_expiry: form.insurance_expiry || undefined,
        insurance_provider: form.insurance_provider || undefined,
        policy_number: form.policy_number || undefined,
      });
      setShowModal(false);
      fetchData();
    } catch (err: any) {
      setFormError(err.response?.data?.detail || 'Failed to save.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Compliance & Licensing</h1>
        {canEdit && (
          <button className="primary-btn" onClick={openModal}>
            <Plus size={18} /> Update Compliance
          </button>
        )}
      </div>

      {/* Proactive alert banners */}
      {!loading && (
        <div className="alert-banner-container">
          {expired.length > 0 && (
            <div className="alert-banner critical">
              <AlertTriangle size={18} />
              <span><strong>{expired.length} item(s)</strong> have already expired — immediate action required.</span>
            </div>
          )}
          {expiring.length > 0 && (
            <div className="alert-banner warning">
              <AlertTriangle size={18} />
              <span><strong>{expiring.length} item(s)</strong> are expiring within 30 days.</span>
            </div>
          )}
          {alerts.length === 0 && (
            <div className="alert-banner" style={{ background: '#f0fdf4', border: '1px solid #86efac', color: '#166534' }}>
              <span>✓ All compliance documents are current. No action required.</span>
            </div>
          )}
        </div>
      )}

      {/* Alert detail table */}
      {!loading && alerts.length > 0 && (
        <>
          <div className="section-title">Compliance Alerts</div>
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vehicle / Entity</th>
                  <th>Document Type</th>
                  <th>Expiry Date</th>
                  <th>Days Remaining</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((a, i) => (
                  <tr key={i}>
                    <td style={{ fontWeight: 600 }}>{a.identifier}</td>
                    <td>{a.compliance_item}</td>
                    <td>{a.expiry_date}</td>
                    <td>{daysLabel(a.days_remaining)}</td>
                    <td>
                      <span className={`status-badge ${a.days_remaining < 0 ? 'badge-expired' : 'badge-expiring'}`}>
                        {a.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {loading && <p style={{ color: '#64748b', textAlign: 'center', padding: '3rem' }}>Loading compliance data...</p>}

      {showModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Update Compliance Dates</h3>
              <button className="close-btn" onClick={() => setShowModal(false)}><X size={22} /></button>
            </div>
            {formError && <div className="error-banner">{formError}</div>}
            <form onSubmit={handleSave}>
              <div className="form-group">
                <label>Vehicle *</label>
                <select required value={form.vehicle_id} onChange={e => setForm({ ...form, vehicle_id: e.target.value })}>
                  <option value="">Select vehicle...</option>
                  {vehicles.map(v => (
                    <option key={v.vehicle_id} value={v.vehicle_id}>{v.registration_no}</option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label>Registration Expiry</label>
                <input type="date" value={form.registration_expiry} onChange={e => setForm({ ...form, registration_expiry: e.target.value })} />
              </div>
              <div className="form-group">
                <label>Emission Test Expiry</label>
                <input type="date" value={form.emission_expiry} onChange={e => setForm({ ...form, emission_expiry: e.target.value })} />
              </div>
              <div className="form-group">
                <label>Insurance Expiry</label>
                <input type="date" value={form.insurance_expiry} onChange={e => setForm({ ...form, insurance_expiry: e.target.value })} />
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Insurance Provider</label>
                  <input type="text" placeholder="e.g. HDFC Ergo" value={form.insurance_provider} onChange={e => setForm({ ...form, insurance_provider: e.target.value })} />
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Policy Number</label>
                  <input type="text" value={form.policy_number} onChange={e => setForm({ ...form, policy_number: e.target.value })} />
                </div>
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn" disabled={saving}>{saving ? 'Saving...' : 'Save'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
