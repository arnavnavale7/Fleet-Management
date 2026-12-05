import React, { useEffect, useState } from 'react';
import { Building2, Plus, Save, Sliders } from 'lucide-react';
import {
  createTenant,
  getSettings,
  getTenants,
  updateSettings,
  type SystemSettings,
  type Tenant,
} from '../../api/phase2';
import '../shared.css';

export default function SettingsPage() {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  // Tenant modal
  const [showTenantModal, setShowTenantModal] = useState(false);
  const [tenantForm, setTenantForm] = useState({
    name: '',
    slug: '',
    plan: 'Starter',
    max_vehicles: 50,
  });
  const [tenantError, setTenantError] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [s, t] = await Promise.all([getSettings(), getTenants()]);
      setSettings(s);
      setTenants(t);
    } catch (err) {
      console.error('Failed to load settings/tenants', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setSaving(true);
    setStatusMsg('');
    try {
      const updated = await updateSettings(settings);
      setSettings(updated);
      setStatusMsg('Settings saved successfully.');
    } catch (err) {
      setStatusMsg('Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleCreateTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    setTenantError('');
    try {
      await createTenant({
        ...tenantForm,
        max_vehicles: Number(tenantForm.max_vehicles),
      });
      setShowTenantModal(false);
      setTenantForm({ name: '', slug: '', plan: 'Starter', max_vehicles: 50 });
      loadData();
    } catch (err: any) {
      setTenantError(err.response?.data?.detail || 'Failed to provision tenant.');
    }
  };

  if (loading) {
    return <div style={{ padding: '2rem', color: '#64748b' }}>Loading settings...</div>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
      <div className="page-header">
        <h1 className="page-title">System Settings & Tenants</h1>
      </div>

      {settings && (
        <form
          onSubmit={handleSaveSettings}
          style={{
            background: '#fff',
            borderRadius: '12px',
            padding: '1.5rem',
            border: '1px solid #e2e8f0',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1.25rem' }}>
            <Sliders size={20} color="#2563eb" />
            <h2 style={{ margin: 0, fontSize: '1.1rem' }}>Workflow, Alert & TCO Configuration</h2>
          </div>

          {statusMsg && (
            <div
              style={{
                padding: '0.75rem 1rem',
                borderRadius: '8px',
                background: '#f0fdf4',
                color: '#166534',
                marginBottom: '1rem',
                fontSize: '0.9rem',
              }}
            >
              {statusMsg}
            </div>
          )}

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
            <div className="form-group">
              <label>Approval SLA Deadline (Hours)</label>
              <input
                type="number"
                min={1}
                max={720}
                value={settings.sla_hours}
                onChange={(e) => setSettings({ ...settings, sla_hours: Number(e.target.value) })}
              />
            </div>

            <div className="form-group">
              <label>Compliance Alert Lead (Days)</label>
              <input
                type="number"
                min={1}
                max={180}
                value={settings.compliance_alert_days}
                onChange={(e) => setSettings({ ...settings, compliance_alert_days: Number(e.target.value) })}
              />
            </div>

            <div className="form-group">
              <label>Maintenance Alert Lead (Days)</label>
              <input
                type="number"
                min={1}
                max={90}
                value={settings.maintenance_alert_days}
                onChange={(e) => setSettings({ ...settings, maintenance_alert_days: Number(e.target.value) })}
              />
            </div>

            <div className="form-group">
              <label>TCO Disposal Threshold (%)</label>
              <input
                type="number"
                step="0.5"
                min={10}
                max={200}
                value={settings.tco_disposal_threshold_pct}
                onChange={(e) =>
                  setSettings({ ...settings, tco_disposal_threshold_pct: Number(e.target.value) })
                }
              />
            </div>
          </div>

          <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', marginTop: '1rem', marginBottom: '1.25rem' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={settings.enable_email_alerts}
                onChange={(e) => setSettings({ ...settings, enable_email_alerts: e.target.checked })}
              />
              Email Notifications
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={settings.enable_sms_alerts}
                onChange={(e) => setSettings({ ...settings, enable_sms_alerts: e.target.checked })}
              />
              SMS Alerts (Phase 2)
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={settings.enable_push_alerts}
                onChange={(e) => setSettings({ ...settings, enable_push_alerts: e.target.checked })}
              />
              Mobile Push Alerts (Phase 2)
            </label>
          </div>

          <button type="submit" className="primary-btn" disabled={saving}>
            <Save size={18} />
            {saving ? 'Saving...' : 'Save Configuration'}
          </button>
        </form>
      )}

      {/* Tenant Provisioning (FR-UM-03) */}
      <div
        style={{
          background: '#fff',
          borderRadius: '12px',
          padding: '1.5rem',
          border: '1px solid #e2e8f0',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Building2 size={20} color="#2563eb" />
            <h2 style={{ margin: 0, fontSize: '1.1rem' }}>Provisioned Tenants (FR-UM-03)</h2>
          </div>
          <button className="primary-btn" onClick={() => setShowTenantModal(true)}>
            <Plus size={18} />
            Provision Tenant
          </button>
        </div>

        <div className="data-table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Organization</th>
                <th>Slug</th>
                <th>Plan</th>
                <th>Max Vehicles</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {tenants.map((t) => (
                <tr key={t.tenant_id}>
                  <td style={{ fontWeight: 600 }}>{t.name}</td>
                  <td><code>{t.slug}</code></td>
                  <td>{t.plan}</td>
                  <td>{t.max_vehicles}</td>
                  <td>
                    <span className={`status-badge ${t.status === 'Active' ? 'status-active' : 'status-disposed'}`}>
                      {t.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {showTenantModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Provision New Tenant</h3>
              <button className="close-btn" onClick={() => setShowTenantModal(false)}>×</button>
            </div>
            {tenantError && <div className="error-banner">{tenantError}</div>}
            <form onSubmit={handleCreateTenant}>
              <div className="form-group">
                <label>Organization Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Acme Logistics Pvt Ltd"
                  value={tenantForm.name}
                  onChange={(e) => setTenantForm({ ...tenantForm, name: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label>Tenant Slug *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. acme-logistics"
                  value={tenantForm.slug}
                  onChange={(e) => setTenantForm({ ...tenantForm, slug: e.target.value.toLowerCase() })}
                />
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Plan</label>
                  <select
                    value={tenantForm.plan}
                    onChange={(e) => setTenantForm({ ...tenantForm, plan: e.target.value })}
                  >
                    <option value="Starter">Starter</option>
                    <option value="Growth">Growth</option>
                    <option value="Enterprise">Enterprise</option>
                  </select>
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Max Vehicles</label>
                  <input
                    type="number"
                    min={1}
                    value={tenantForm.max_vehicles}
                    onChange={(e) => setTenantForm({ ...tenantForm, max_vehicles: Number(e.target.value) })}
                  />
                </div>
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowTenantModal(false)}>
                  Cancel
                </button>
                <button type="submit" className="primary-btn">Provision</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
