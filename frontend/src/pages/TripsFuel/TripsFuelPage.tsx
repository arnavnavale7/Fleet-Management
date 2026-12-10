import React, { useEffect, useState } from 'react';
import { Plus, X, AlertTriangle, Check, XCircle, AlertCircle, MapPin, Camera } from 'lucide-react';
import { getTrips, createTrip, type TripRecord } from '../../api/trips';
import { getFuelEntries, getPendingFuel, createFuelEntry, reviewFuelEntry, type FuelRecord } from '../../api/fuel';
import { getVehicles, type Vehicle } from '../../api/vehicles';
import { listIncidents, updateIncidentStatus, type IncidentRecord } from '../../api/phase2';
import { useAuth } from '../../context/AuthContext';
import '../shared.css';
import './TripsFuel.css';

export default function TripsFuelPage() {
  const { role } = useAuth();
  const [activeTab, setActiveTab] = useState<'trips' | 'fuel' | 'incidents'>('trips');
  
  const [trips, setTrips] = useState<TripRecord[]>([]);
  const [fuelEntries, setFuelEntries] = useState<FuelRecord[]>([]);
  const [pendingFuel, setPendingFuel] = useState<FuelRecord[]>([]);
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [previewPhoto, setPreviewPhoto] = useState<string | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);

  // Modals
  const [showTripModal, setShowTripModal] = useState(false);
  const [showFuelModal, setShowFuelModal] = useState(false);
  
  // Trip Form
  const [tripForm, setTripForm] = useState({ vehicle_id: '', start_odometer: '', end_odometer: '', purpose: '' });
  const [tripError, setTripError] = useState('');
  
  // Fuel Form
  const [fuelForm, setFuelForm] = useState({ vehicle_id: '', quantity_litres: '', unit_cost: '', date: new Date().toISOString().split('T')[0], fuel_station: '' });
  const [fuelError, setFuelError] = useState('');

  // Review Reject Form
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState('');

  const canReview = role === 'Accounts' || role === 'Admin' || role === 'SuperAdmin';

  const fetchData = async () => {
    setLoading(true);
    try {
      const [t, f, p, v, inc] = await Promise.all([
        getTrips({ limit: 100 }),
        getFuelEntries({ limit: 100 }),
        canReview ? getPendingFuel({ limit: 50 }) : Promise.resolve({ fuel_entries: [] }),
        getVehicles({ limit: 200 }),
        listIncidents().catch(() => []),
      ]);
      setTrips(t.trips);
      setFuelEntries(f.fuel_entries);
      setPendingFuel(p.fuel_entries || []);
      setVehicles(v.vehicles);
      setIncidents(inc);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [role]);

  const regNo = (id: string) => vehicles.find(v => v.vehicle_id === id)?.registration_no ?? id.slice(0, 8);

  const handleCreateTrip = async (e: React.FormEvent) => {
    e.preventDefault();
    setTripError('');
    try {
      await createTrip({
        vehicle_id: tripForm.vehicle_id,
        start_odometer: Number(tripForm.start_odometer),
        end_odometer: Number(tripForm.end_odometer),
        purpose: tripForm.purpose || undefined
      });
      setShowTripModal(false);
      fetchData();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        setTripError(detail.map(d => d.msg).join(', '));
      } else {
        setTripError(detail || 'Failed to log trip.');
      }
    }
  };

  const handleCreateFuel = async (e: React.FormEvent) => {
    e.preventDefault();
    setFuelError('');
    try {
      const qty = Number(fuelForm.quantity_litres);
      const unit = Number(fuelForm.unit_cost);
      await createFuelEntry({
        vehicle_id: fuelForm.vehicle_id,
        quantity_litres: qty,
        unit_cost: unit,
        total_cost: qty * unit,
        date: fuelForm.date,
        fuel_station: fuelForm.fuel_station || undefined
      });
      setShowFuelModal(false);
      fetchData();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        setFuelError(detail.map(d => d.msg).join(', '));
      } else {
        setFuelError(detail || 'Failed to log fuel.');
      }
    }
  };

  const handleReview = async (id: string, approved: boolean, reason?: string) => {
    try {
      await reviewFuelEntry(id, { approved, rejection_reason: reason });
      setRejectId(null);
      fetchData();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Failed to review entry.');
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Trip & Fuel Logs</h1>
        <div className="action-bar">
          <button className="secondary-btn" onClick={() => { setTripError(''); setTripForm({ vehicle_id: '', start_odometer: '', end_odometer: '', purpose: '' }); setShowTripModal(true); }}>
            <Plus size={18} /> Log Trip
          </button>
          <button className="primary-btn" onClick={() => { setFuelError(''); setFuelForm({ vehicle_id: '', quantity_litres: '', unit_cost: '', date: new Date().toISOString().split('T')[0], fuel_station: '' }); setShowFuelModal(true); }}>
            <Plus size={18} /> Log Fuel
          </button>
        </div>
      </div>

      <div className="tabs-container">
        <button className={`tab-btn ${activeTab === 'trips' ? 'active' : ''}`} onClick={() => setActiveTab('trips')}>
          Trip Logs
        </button>
        <button className={`tab-btn ${activeTab === 'fuel' ? 'active' : ''}`} onClick={() => setActiveTab('fuel')}>
          Fuel Ledger {pendingFuel.length > 0 && <span style={{ background: '#f59e0b', color: 'white', borderRadius: '50%', padding: '0.1rem 0.4rem', fontSize: '0.7rem', marginLeft: '0.5rem' }}>{pendingFuel.length}</span>}
        </button>
        <button className={`tab-btn ${activeTab === 'incidents' ? 'active' : ''}`} onClick={() => setActiveTab('incidents')}>
          Accidents &amp; Incidents {incidents.filter(i => i.status !== 'Resolved').length > 0 && (
            <span style={{ background: '#dc2626', color: 'white', borderRadius: '50%', padding: '0.1rem 0.45rem', fontSize: '0.7rem', marginLeft: '0.5rem' }}>
              {incidents.filter(i => i.status !== 'Resolved').length}
            </span>
          )}
        </button>
      </div>

      {loading ? (
        <p style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>Loading...</p>
      ) : activeTab === 'trips' ? (
        <div className="data-table-container">
          <table className="data-table">
            <thead>
              <tr>
                <th>Vehicle</th>
                <th>Distance (km)</th>
                <th>Odometer Range</th>
                <th>Purpose</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {trips.length === 0 ? (
                <tr><td colSpan={5} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No trips found.</td></tr>
              ) : trips.map(t => (
                <tr key={t.trip_id}>
                  <td style={{ fontWeight: 600 }}>{regNo(t.vehicle_id)}</td>
                  <td>
                    {t.distance_km}
                    {t.anomaly_flag && <span className="anomaly-badge" style={{ marginLeft: '0.5rem' }}><AlertCircle size={12} /> Flag</span>}
                  </td>
                  <td>{t.start_odometer} - {t.end_odometer}</td>
                  <td>{t.purpose || '—'}</td>
                  <td>
                    <span className={`status-badge ${t.status === 'COMPLETED' ? 'badge-completed' : 'badge-overdue'}`}>{t.status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : activeTab === 'fuel' ? (
        <div>
          {/* Approval Queue */}
          {canReview && (
            <div className="queue-container">
              <div className="queue-title">
                <AlertTriangle size={18} /> Pending Fuel Approvals ({pendingFuel.length})
              </div>
              {pendingFuel.length === 0 ? (
                <p style={{ margin: 0, fontSize: '0.875rem', color: '#92400e' }}>
                  No pending fuel approvals right now. Newly submitted fuel entries will appear here for manual Approve / Reject review.
                </p>
              ) : (
                <div className="data-table-container" style={{ marginBottom: 0 }}>
                  <table className="data-table" style={{ background: 'white' }}>
                    <thead>
                      <tr>
                        <th>Vehicle</th>
                        <th>Date</th>
                        <th>Qty (L)</th>
                        <th>Total (₹)</th>
                        <th>Flags</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pendingFuel.map(f => (
                        <tr key={f.fuel_id}>
                          <td style={{ fontWeight: 600 }}>{regNo(f.vehicle_id)}</td>
                          <td>{f.date}</td>
                          <td>{f.quantity_litres}L</td>
                          <td>₹{f.total_cost}</td>
                          <td>{f.anomaly_flag ? <span className="anomaly-badge"><AlertCircle size={12} /> Exceeds Tank Cap</span> : '—'}</td>
                          <td>
                            <div className="action-bar">
                              <button className="action-btn success" title="Approve" onClick={() => handleReview(f.fuel_id, true)}><Check size={14} /> Approve</button>
                              <button className="action-btn" style={{ color: '#b91c1c', borderColor: '#fca5a5' }} title="Reject" onClick={() => { setRejectReason(''); setRejectId(f.fuel_id); }}><XCircle size={14} /> Reject</button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Historical Ledger */}
          <div className="section-title">Fuel Ledger</div>
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vehicle</th>
                  <th>Date</th>
                  <th>Qty (L)</th>
                  <th>Unit Cost</th>
                  <th>Total Cost</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {fuelEntries.length === 0 ? (
                  <tr><td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No fuel entries.</td></tr>
                ) : fuelEntries.map(f => (
                  <tr key={f.fuel_id}>
                    <td style={{ fontWeight: 600 }}>{regNo(f.vehicle_id)}</td>
                    <td>{f.date}</td>
                    <td>{f.quantity_litres}</td>
                    <td>₹{f.unit_cost}</td>
                    <td>₹{f.total_cost}</td>
                    <td>
                      <span className={`status-badge ${f.status === 'APPROVED' ? 'badge-completed' : (f.status === 'REJECTED' ? 'badge-overdue' : 'badge-scheduled')}`}>
                        {f.status}
                      </span>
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
                <th>Vehicle</th>
                <th>Severity</th>
                <th>Incident Details</th>
                <th>Location &amp; GPS</th>
                <th>Photos</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {incidents.length === 0 ? (
                <tr><td colSpan={7} style={{ textAlign: 'center', padding: '2rem', color: '#64748b' }}>No accidents or road incidents reported.</td></tr>
              ) : incidents.map((inc) => (
                <tr key={inc.incident_id}>
                  <td style={{ fontWeight: 600 }}>{regNo(inc.vehicle_id)}</td>
                  <td>
                    <span className={`status-badge ${inc.severity === 'Critical' || inc.severity === 'Severe' ? 'badge-expired' : inc.severity === 'Moderate' ? 'badge-expiring' : 'badge-scheduled'}`}>
                      {inc.severity}
                    </span>
                  </td>
                  <td>
                    <div style={{ fontWeight: 600, color: '#0f172a' }}>{inc.title}</div>
                    <div style={{ fontSize: '0.8rem', color: '#64748b', marginTop: 2 }}>{inc.description}</div>
                    <div style={{ fontSize: '0.75rem', color: '#94a3b8', marginTop: 2 }}>{new Date(inc.created_at).toLocaleString()}</div>
                  </td>
                  <td>
                    {inc.location_text && <div style={{ fontSize: '0.8rem', marginBottom: 4 }}>{inc.location_text}</div>}
                    {inc.lat !== null && inc.lng !== null ? (
                      <a
                        href={`https://www.google.com/maps?q=${inc.lat},${inc.lng}`}
                        target="_blank"
                        rel="noreferrer"
                        style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#1d4ed8', fontSize: '0.8rem', fontWeight: 600, textDecoration: 'none' }}
                      >
                        <MapPin size={14} /> {inc.lat.toFixed(4)}, {inc.lng.toFixed(4)}
                      </a>
                    ) : (
                      <span style={{ color: '#94a3b8', fontSize: '0.8rem' }}>—</span>
                    )}
                  </td>
                  <td>
                    {inc.photos.length === 0 ? (
                      <span style={{ color: '#94a3b8', fontSize: '0.8rem' }}>None</span>
                    ) : (
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {inc.photos.map((src, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => setPreviewPhoto(src)}
                            style={{ padding: 0, border: '1px solid #cbd5e1', borderRadius: 6, overflow: 'hidden', cursor: 'pointer', background: 'none' }}
                            title="Click to enlarge"
                          >
                            <img src={src} alt={`Accident ${idx + 1}`} style={{ width: 44, height: 44, objectFit: 'cover', display: 'block' }} />
                          </button>
                        ))}
                      </div>
                    )}
                  </td>
                  <td>
                    <span className={`status-badge ${inc.status === 'Resolved' ? 'badge-completed' : inc.status === 'UnderReview' ? 'badge-expiring' : 'badge-overdue'}`}>
                      {inc.status}
                    </span>
                  </td>
                  <td>
                    {(role === 'Admin' || role === 'Manager' || role === 'SuperAdmin') && inc.status !== 'Resolved' && (
                      <div className="action-bar">
                        {inc.status === 'Reported' && (
                          <button
                            className="action-btn"
                            onClick={async () => {
                              await updateIncidentStatus(inc.incident_id, 'UnderReview');
                              fetchData();
                            }}
                          >
                            Review
                          </button>
                        )}
                        <button
                          className="action-btn success"
                          onClick={async () => {
                            await updateIncidentStatus(inc.incident_id, 'Resolved');
                            fetchData();
                          }}
                        >
                          Resolve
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

      {previewPhoto && (
        <div className="modal-overlay" onClick={() => setPreviewPhoto(null)}>
          <div className="modal-content" style={{ maxWidth: 680, padding: '1rem' }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header" style={{ marginBottom: '0.75rem' }}>
              <h3 style={{ display: 'flex', alignItems: 'center', gap: 8 }}><Camera size={18} /> Accident Photo</h3>
              <button className="close-btn" onClick={() => setPreviewPhoto(null)}><X size={20} /></button>
            </div>
            <img src={previewPhoto} alt="Accident full size" style={{ width: '100%', maxHeight: '72vh', objectFit: 'contain', borderRadius: 8 }} />
          </div>
        </div>
      )}

      {/* Trip Modal */}
      {showTripModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Log Trip</h3>
              <button className="close-btn" onClick={() => setShowTripModal(false)}><X size={22} /></button>
            </div>
            {tripError && <div className="error-banner">{tripError}</div>}
            <form onSubmit={handleCreateTrip}>
              <div className="form-group">
                <label>Vehicle *</label>
                <select required value={tripForm.vehicle_id} onChange={e => setTripForm({ ...tripForm, vehicle_id: e.target.value })}>
                  <option value="">Select vehicle...</option>
                  {vehicles.map(v => <option key={v.vehicle_id} value={v.vehicle_id}>{v.registration_no}</option>)}
                </select>
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Start Odometer *</label>
                  <input type="number" required min="0" value={tripForm.start_odometer} onChange={e => setTripForm({ ...tripForm, start_odometer: e.target.value })} />
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>End Odometer *</label>
                  <input type="number" required min="0" value={tripForm.end_odometer} onChange={e => setTripForm({ ...tripForm, end_odometer: e.target.value })} />
                </div>
              </div>
              <div className="form-group">
                <label>Purpose</label>
                <input type="text" value={tripForm.purpose} onChange={e => setTripForm({ ...tripForm, purpose: e.target.value })} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowTripModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn">Save</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Fuel Modal */}
      {showFuelModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>Log Fuel</h3>
              <button className="close-btn" onClick={() => setShowFuelModal(false)}><X size={22} /></button>
            </div>
            {fuelError && <div className="error-banner">{fuelError}</div>}
            <form onSubmit={handleCreateFuel}>
              <div className="form-group">
                <label>Vehicle *</label>
                <select required value={fuelForm.vehicle_id} onChange={e => setFuelForm({ ...fuelForm, vehicle_id: e.target.value })}>
                  <option value="">Select vehicle...</option>
                  {vehicles.map(v => <option key={v.vehicle_id} value={v.vehicle_id}>{v.registration_no}</option>)}
                </select>
              </div>
              <div className="form-group">
                <label>Date *</label>
                <input type="date" required value={fuelForm.date} onChange={e => setFuelForm({ ...fuelForm, date: e.target.value })} />
              </div>
              <div style={{ display: 'flex', gap: '1rem' }}>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Quantity (L) *</label>
                  <input type="number" step="0.1" required min="0" value={fuelForm.quantity_litres} onChange={e => setFuelForm({ ...fuelForm, quantity_litres: e.target.value })} />
                </div>
                <div className="form-group" style={{ flex: 1 }}>
                  <label>Unit Cost (₹) *</label>
                  <input type="number" step="0.1" required min="0" value={fuelForm.unit_cost} onChange={e => setFuelForm({ ...fuelForm, unit_cost: e.target.value })} />
                </div>
              </div>
              <div className="form-group">
                <label>Station Name</label>
                <input type="text" value={fuelForm.fuel_station} onChange={e => setFuelForm({ ...fuelForm, fuel_station: e.target.value })} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setShowFuelModal(false)}>Cancel</button>
                <button type="submit" className="primary-btn">Save</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject Modal */}
      {rejectId && (
        <div className="modal-overlay">
          <div className="modal-content" style={{ maxWidth: '400px' }}>
            <div className="modal-header">
              <h3>Reject Fuel Entry</h3>
              <button className="close-btn" onClick={() => setRejectId(null)}><X size={22} /></button>
            </div>
            <form onSubmit={(e) => { e.preventDefault(); handleReview(rejectId, false, rejectReason); }}>
              <div className="form-group">
                <label>Rejection Reason *</label>
                <textarea required rows={3} value={rejectReason} onChange={e => setRejectReason(e.target.value)} />
              </div>
              <div className="form-actions">
                <button type="button" className="secondary-btn" onClick={() => setRejectId(null)}>Cancel</button>
                <button type="submit" className="primary-btn" style={{ background: '#b91c1c' }}>Confirm Reject</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
