import React, { useEffect, useState } from 'react';
import { AlertTriangle, TrendingUp, CheckCircle, XCircle, DollarSign, Archive, Download, Clock } from 'lucide-react';
import { getVehicleCost, getDisposalThresholdAlerts, type VehicleCost, type ThresholdAlert } from '../../api/cost';
import { listDisposals, requestDisposal, reviewDisposal, finalizeDisposal, type DisposalRecord } from '../../api/disposal';
import {
  downloadTcoCsv,
  listWorkflowApprovals,
  actOnWorkflowApproval,
  checkWorkflowSla,
  getFleetTcoAnalytics,
  getFuelEfficiencyReport,
  type WorkflowApproval,
  type FleetTcoAnalytics,
  type FuelEfficiencyRow,
} from '../../api/phase2';
import {
  CostBreakdownDonut,
  VehicleTcoBarChart,
  FuelEfficiencyLeaderboard,
} from '../../components/Charts/FleetCharts';
import { getVehicles, type Vehicle } from '../../api/vehicles';
import { useAuth } from '../../context/AuthContext';
import '../shared.css';
import './TCODisposal.css';

export default function TCODisposalPage() {
  const { role } = useAuth();
  const [activeTab, setActiveTab] = useState<'tco' | 'disposal' | 'workflows'>('tco');
  const [workflows, setWorkflows] = useState<WorkflowApproval[]>([]);
  const [fleetAnalytics, setFleetAnalytics] = useState<FleetTcoAnalytics | null>(null);
  const [efficiencyRows, setEfficiencyRows] = useState<FuelEfficiencyRow[]>([]);
  
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicle, setSelectedVehicle] = useState('');
  const [costData, setCostData] = useState<VehicleCost | null>(null);
  const [alerts, setAlerts] = useState<ThresholdAlert[]>([]);
  const [disposals, setDisposals] = useState<DisposalRecord[]>([]);
  const [loading, setLoading] = useState(true);

  // Modals
  const [showRequestModal, setShowRequestModal] = useState(false);
  const [showFinalizeModal, setShowFinalizeModal] = useState(false);
  const [showRejectModal, setShowRejectModal] = useState(false);

  // Forms
  const [requestForm, setRequestForm] = useState({ vehicle_id: '', reason: '' });
  const [finalizeForm, setFinalizeForm] = useState({ disposal_id: '', disposal_method: 'SALE', sale_value: '' });
  const [rejectForm, setRejectForm] = useState({ disposal_id: '', remarks: '' });
  const [actionError, setActionError] = useState('');

  const canApprove = role === 'Manager' || role === 'SuperAdmin';
  const canRequest = role === 'Admin' || role === 'SuperAdmin';

  const fetchData = async () => {
    setLoading(true);
    try {
      const [v, a, d, wf, analyticsRes, effRes] = await Promise.all([
        getVehicles({ limit: 200 }),
        getDisposalThresholdAlerts(50), // Warn if > 50%
        listDisposals({ limit: 100 }),
        listWorkflowApprovals().catch(() => []),
        getFleetTcoAnalytics().catch(() => null),
        getFuelEfficiencyReport().catch(() => []),
      ]);
      setVehicles(v.vehicles);
      setAlerts(a);
      setDisposals(d.disposals || []);
      setWorkflows(wf);
      setFleetAnalytics(analyticsRes);
      setEfficiencyRows(effRes);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [role]);

  useEffect(() => {
    if (selectedVehicle) {
      getVehicleCost(selectedVehicle).then(setCostData).catch(console.error);
    } else {
      setCostData(null);
    }
  }, [selectedVehicle]);

  const regNo = (id: string) => vehicles.find(v => v.vehicle_id === id)?.registration_no ?? id.slice(0, 8);

  const handleRequestDisposal = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionError('');
    try {
      await requestDisposal(requestForm.vehicle_id, requestForm.reason);
      setShowRequestModal(false);
      fetchData();
    } catch (err: any) {
      setActionError(err.response?.data?.detail || 'Failed to request disposal.');
    }
  };

  const handleReview = async (id: string, approved: boolean, remarks: string) => {
    try {
      await reviewDisposal(id, { status: approved ? 'Approved' : 'Rejected', remarks: remarks || 'Approved' });
      setShowRejectModal(false);
      fetchData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to review disposal.');
    }
  };

  const handleFinalize = async (e: React.FormEvent) => {
    e.preventDefault();
    setActionError('');
    try {
      await finalizeDisposal(finalizeForm.disposal_id, {
        disposal_method: finalizeForm.disposal_method,
        sale_value: Number(finalizeForm.sale_value)
      });
      setShowFinalizeModal(false);
      fetchData();
      if (selectedVehicle) {
        getVehicleCost(selectedVehicle).then(setCostData).catch(console.error);
      }
    } catch (err: any) {
      setActionError(err.response?.data?.detail || 'Failed to finalize disposal.');
    }
  };

  const activeVehicles = vehicles.filter(v => {
    const s = v.status ? v.status.toUpperCase() : '';
    return !s.includes('DISPOSED');
  });

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Cost & Disposal</h1>
        {activeTab === 'tco' && (
          <button className="secondary-btn" onClick={() => downloadTcoCsv()}>
            <Download size={18} /> Export TCO CSV
          </button>
        )}
        {canRequest && activeTab === 'disposal' && (
          <button className="primary-btn" onClick={() => { setActionError(''); setRequestForm({ vehicle_id: '', reason: '' }); setShowRequestModal(true); }}>
            <Archive size={18} /> Request Disposal
          </button>
        )}
        {canApprove && activeTab === 'workflows' && (
          <button
            className="secondary-btn"
            onClick={async () => {
              const res = await checkWorkflowSla();
              alert(`SLA check complete. Escalated: ${res.escalated_count}`);
              fetchData();
            }}
          >
            <Clock size={18} /> Check & Escalate SLAs
          </button>
        )}
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid #e2e8f0', marginBottom: '1.5rem' }}>
        <button className={`tab-btn ${activeTab === 'tco' ? 'active' : ''}`} style={{ padding: '0.75rem 1.5rem', background: 'none', border: 'none', borderBottom: `2px solid ${activeTab === 'tco' ? '#0ea5e9' : 'transparent'}`, fontWeight: 500, color: activeTab === 'tco' ? '#0ea5e9' : '#64748b', cursor: 'pointer' }} onClick={() => setActiveTab('tco')}>
          TCO & Alerts
        </button>
        <button className={`tab-btn ${activeTab === 'disposal' ? 'active' : ''}`} style={{ padding: '0.75rem 1.5rem', background: 'none', border: 'none', borderBottom: `2px solid ${activeTab === 'disposal' ? '#0ea5e9' : 'transparent'}`, fontWeight: 500, color: activeTab === 'disposal' ? '#0ea5e9' : '#64748b', cursor: 'pointer' }} onClick={() => setActiveTab('disposal')}>
          Disposal Workflow
        </button>
        <button className={`tab-btn ${activeTab === 'workflows' ? 'active' : ''}`} style={{ padding: '0.75rem 1.5rem', background: 'none', border: 'none', borderBottom: `2px solid ${activeTab === 'workflows' ? '#0ea5e9' : 'transparent'}`, fontWeight: 500, color: activeTab === 'workflows' ? '#0ea5e9' : '#64748b', cursor: 'pointer' }} onClick={() => setActiveTab('workflows')}>
          Approval Chains & SLA ({workflows.length})
        </button>
      </div>

      {loading ? (
        <p style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>Loading...</p>
      ) : activeTab === 'tco' ? (
        <div>
          {/* Alerts */}
          {alerts.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '2rem' }}>
              {alerts.map(a => (
                <div key={a.vehicle_id} className="alert-banner warning">
                  <AlertTriangle size={20} />
                  <div>
                    <strong>{a.registration_no}</strong> has exceeded the 50% cost threshold! 
                    (Cumulative Cost: ₹{a.cumulative_cost} | {Math.round(a.threshold_exceeded_percent)}% of Purchase Cost)
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Visual Fleet Charts & Fuel Efficiency Leaderboard */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 'var(--space-5)', marginBottom: 'var(--space-6)' }}>
            {fleetAnalytics && <CostBreakdownDonut totals={fleetAnalytics.totals} />}
            {fleetAnalytics && <VehicleTcoBarChart vehicles={fleetAnalytics.vehicles} />}
            <FuelEfficiencyLeaderboard rows={efficiencyRows} />
          </div>

          {/* TCO Calculator */}
          <div className="tco-dashboard">
            <h2 className="section-title"><TrendingUp size={20} /> Vehicle Cost Dashboard</h2>
            <div className="form-group" style={{ maxWidth: '300px', marginTop: '1rem' }}>
              <select value={selectedVehicle} onChange={e => setSelectedVehicle(e.target.value)}>
                <option value="">-- Select a vehicle --</option>
                {vehicles.map(v => <option key={v.vehicle_id} value={v.vehicle_id}>{v.registration_no}</option>)}
              </select>
            </div>

            {costData ? (
              <div className="tco-grid">
                <div className="tco-card">
                  <div className="label">Purchase Cost</div>
                  <div className="value">₹{costData.purchase_cost}</div>
                </div>
                <div className="tco-card">
                  <div className="label">Fuel Cost (YTD)</div>
                  <div className="value">₹{costData.fuel_cost_ytd}</div>
                </div>
                <div className="tco-card">
                  <div className="label">Maintenance Cost (YTD)</div>
                  <div className="value">₹{costData.maintenance_cost_ytd}</div>
                </div>
                <div className="tco-card">
                  <div className="label">Insurance Cost (YTD)</div>
                  <div className="value">₹{costData.insurance_cost_ytd}</div>
                </div>
                {costData.disposal_value > 0 && (
                  <div className="tco-card" style={{ borderColor: '#fde047' }}>
                    <div className="label">Sale Value</div>
                    <div className="value" style={{ color: '#ca8a04' }}>- ₹{costData.disposal_value}</div>
                  </div>
                )}
                <div className="tco-card total">
                  <div className="label">Total Cost of Ownership</div>
                  <div className="value">₹{costData.tco}</div>
                </div>
              </div>
            ) : selectedVehicle ? (
              <p style={{ marginTop: '1rem', color: '#64748b' }}>Loading cost data...</p>
            ) : (
              <p style={{ marginTop: '1rem', color: '#64748b' }}>Select a vehicle to view its TCO breakdown.</p>
            )}
          </div>
        </div>
      ) : activeTab === 'disposal' ? (
        <div className="disposal-queue">
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vehicle</th>
                  <th>Request Date</th>
                  <th>Reason</th>
                  <th>Status</th>
                  <th>Sale Value</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {disposals.length === 0 ? (
                  <tr><td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No disposal requests.</td></tr>
                ) : disposals.map(d => (
                  <tr key={d.disposal_id}>
                    <td style={{ fontWeight: 600 }}>{regNo(d.vehicle_id)}</td>
                    <td>{new Date(d.created_at).toLocaleDateString()}</td>
                    <td>
                      {d.reason}
                      {d.threshold_exceeded && <span className="anomaly-badge" style={{ marginLeft: '0.5rem' }}>Threshold Exceeded</span>}
                    </td>
                    <td>
                      <span className={`status-badge ${d.status === 'Approved' ? 'badge-completed' : (d.status === 'Rejected' ? 'badge-overdue' : 'badge-scheduled')}`}>
                        {d.status}
                      </span>
                    </td>
                    <td>{d.sale_value ? `₹${d.sale_value}` : '—'}</td>
                    <td>
                      <div className="disposal-actions">
                        {d.status === 'PendingApproval' && canApprove && (
                          <>
                            <button className="action-btn success" title="Approve" onClick={() => handleReview(d.disposal_id, true, 'Approved by Manager')}><CheckCircle size={16} /></button>
                            <button className="action-btn" style={{ color: '#b91c1c', borderColor: '#fca5a5' }} title="Reject" onClick={() => { setRejectForm({ disposal_id: d.disposal_id, remarks: '' }); setShowRejectModal(true); }}><XCircle size={16} /></button>
                          </>
                        )}
                        {d.status === 'Approved' && !d.sale_value && canApprove && (
                          <button className="secondary-btn" style={{ padding: '0.25rem 0.5rem', fontSize: '0.75rem' }} onClick={() => { setActionError(''); setFinalizeForm({ disposal_id: d.disposal_id, disposal_method: 'SALE', sale_value: '' }); setShowFinalizeModal(true); }}>
                            <DollarSign size={14} style={{ display: 'inline' }} /> Finalize
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="data-table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Type</th>
                <th>Chain</th>
                <th>Current Step</th>
                <th>SLA Deadline</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {workflows.length === 0 ? (
                <tr><td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No workflow approval items yet.</td></tr>
              ) : workflows.map((w) => (
                <tr key={w.request_id}>
                  <td style={{ fontWeight: 600 }}>{w.request_type}</td>
                  <td>{w.chain.join(' → ')}</td>
                  <td>{w.current_step_role}</td>
                  <td>{w.sla_deadline ? w.sla_deadline.replace('T', ' ').slice(0, 16) : '—'}</td>
                  <td>
                    <span className={`status-badge ${w.status === 'Approved' ? 'status-active' : w.status === 'SLA_Breached' || w.status === 'Rejected' ? 'status-disposed' : 'status-maintenance'}`}>
                      {w.status}
                    </span>
                  </td>
                  <td>
                    {(w.status === 'Pending' || w.status === 'SLA_Breached') && (canApprove || role === 'Accounts') && (
                      <div style={{ display: 'flex', gap: '0.4rem' }}>
                        <button
                          className="action-btn success"
                          onClick={async () => {
                            const remarks = window.prompt('Enter approval remarks:') || '';
                            if (!remarks.trim()) return;
                            try {
                              await actOnWorkflowApproval(w.request_id, 'Approve', remarks);
                              fetchData();
                            } catch (err: any) {
                              alert(err.response?.data?.detail || 'Action failed.');
                            }
                          }}
                        >
                          Approve
                        </button>
                        <button
                          className="action-btn"
                          style={{ color: '#b91c1c' }}
                          onClick={async () => {
                            const remarks = window.prompt('Enter rejection remarks:') || '';
                            if (!remarks.trim()) return;
                            try {
                              await actOnWorkflowApproval(w.request_id, 'Reject', remarks);
                              fetchData();
                            } catch (err: any) {
                              alert(err.response?.data?.detail || 'Action failed.');
                            }
                          }}
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Request Modal */}
      {showRequestModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Request Disposal</h3>
              <button className="close-btn" onClick={() => setShowRequestModal(false)}>&times;</button>
            </div>
            {actionError && <div className="error-banner">{actionError}</div>}
            <form onSubmit={handleRequestDisposal}>
              <div className="form-group">
                <label>Vehicle *</label>
                <select required value={requestForm.vehicle_id} onChange={e => setRequestForm({ ...requestForm, vehicle_id: e.target.value })}>
                  <option value="">Select vehicle...</option>
                  {activeVehicles.map(v => <option key={v.vehicle_id} value={v.vehicle_id}>{v.registration_no}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Reason *</label>
                <textarea required rows={3} value={requestForm.reason} onChange={e => setRequestForm({ ...requestForm, reason: e.target.value })} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowRequestModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn">Submit Request</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Finalize Modal */}
      {showFinalizeModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Finalize Disposal</h3>
              <button className="close-btn" onClick={() => setShowFinalizeModal(false)}>&times;</button>
            </div>
            {actionError && <div className="error-banner">{actionError}</div>}
            <form onSubmit={handleFinalize}>
              <div className="form-group">
                <label>Disposal Method *</label>
                <select required value={finalizeForm.disposal_method} onChange={e => setFinalizeForm({ ...finalizeForm, disposal_method: e.target.value })}>
                  <option value="SALE">Sale</option>
                  <option value="SCRAP">Scrap</option>
                  <option value="RETURN">Return (Lease)</option>
                </select>
              </div>
              <div className="form-group">
                <label>Sale Value (₹) *</label>
                <input type="number" required min="0" value={finalizeForm.sale_value} onChange={e => setFinalizeForm({ ...finalizeForm, sale_value: e.target.value })} />
                <small style={{ color: '#64748b' }}>Enter 0 if scrapped or returned with no value.</small>
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowFinalizeModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn">Finalize</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject Modal */}
      {showRejectModal && (
        <div className="modal-overlay">
          <div className="modal-content" style={{ maxWidth: '400px' }}>
            <div className="modal-header">
              <h3>Reject Disposal</h3>
              <button className="close-btn" onClick={() => setShowRejectModal(false)}>&times;</button>
            </div>
            <form onSubmit={(e) => { e.preventDefault(); handleReview(rejectForm.disposal_id, false, rejectForm.remarks); }}>
              <div className="form-group">
                <label>Rejection Remarks *</label>
                <textarea required rows={3} value={rejectForm.remarks} onChange={e => setRejectForm({ ...rejectForm, remarks: e.target.value })} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowRejectModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn" style={{ background: '#b91c1c' }}>Confirm Reject</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
