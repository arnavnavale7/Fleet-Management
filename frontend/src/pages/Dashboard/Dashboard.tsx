import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Car, FileCheck, Wrench, Fuel, DollarSign, Archive, TrendingUp } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { getVehicles, type Vehicle } from '../../api/vehicles';
import { getComplianceRecords, type ComplianceRecord } from '../../api/compliance';
import { getMaintenance, type MaintenanceRecord } from '../../api/maintenance';
import { getPendingFuel, type FuelListResponse } from '../../api/fuel';
import { getDisposalThresholdAlerts, type ThresholdAlert } from '../../api/cost';
import { listDisposals, type DisposalListResponse } from '../../api/disposal';
import {
  getFleetTcoAnalytics,
  getFuelEfficiencyReport,
  type FleetTcoAnalytics,
  type FuelEfficiencyRow,
} from '../../api/phase2';
import { CostBreakdownDonut, FuelEfficiencyLeaderboard } from '../../components/Charts/FleetCharts';
import '../shared.css';
import './Dashboard.css';

export default function Dashboard() {
  const { user, role } = useAuth();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);

  // Aggregated state
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [compliance, setCompliance] = useState<ComplianceRecord[]>([]);
  const [maintenance, setMaintenance] = useState<MaintenanceRecord[]>([]);
  const [fuelPending, setFuelPending] = useState(0);
  const [tcoAlerts, setTcoAlerts] = useState<ThresholdAlert[]>([]);
  const [disposalPending, setDisposalPending] = useState(0);
  const [tcoAnalytics, setTcoAnalytics] = useState<FleetTcoAnalytics | null>(null);
  const [efficiencyRows, setEfficiencyRows] = useState<FuelEfficiencyRow[]>([]);

  useEffect(() => {
    let isMounted = true;
    const fetchDashboardData = async () => {
      setLoading(true);
      try {
        const promises = [
          getVehicles({ limit: 100 }),
          getComplianceRecords(undefined), // Get all compliance
          getMaintenance({ limit: 100 })
        ];

        // Role specific fetching
        if (role === 'Accounts' || role === 'SuperAdmin') {
          promises.push(getPendingFuel({ limit: 1 }));
        } else {
          promises.push(Promise.resolve({ total: 0, fuel_entries: [] }));
        }

        if (role === 'Manager' || role === 'SuperAdmin') {
          promises.push(getDisposalThresholdAlerts(50) as any);
          promises.push(listDisposals({ status: 'PendingApproval', limit: 1 }) as any);
        } else {
          promises.push(Promise.resolve([]));
          promises.push(Promise.resolve({ total: 0, disposals: [] }));
        }

        const results = await Promise.allSettled(promises);

        if (!isMounted) return;

        if (results[0].status === 'fulfilled') setVehicles(results[0].value.vehicles || []);
        if (results[1].status === 'fulfilled') setCompliance((results[1].value as any).records || []);
        if (results[2].status === 'fulfilled') setMaintenance(results[2].value.records || []);
        if (results[3].status === 'fulfilled') setFuelPending((results[3].value as FuelListResponse).total || 0);
        if (results[4].status === 'fulfilled') setTcoAlerts(results[4].value as ThresholdAlert[]);
        if (results[5].status === 'fulfilled') setDisposalPending((results[5].value as DisposalListResponse).total || 0);

        if (role !== 'Driver') {
          const [tcoRes, effRes] = await Promise.allSettled([
            getFleetTcoAnalytics(),
            getFuelEfficiencyReport(),
          ]);
          if (isMounted) {
            if (tcoRes.status === 'fulfilled') setTcoAnalytics(tcoRes.value);
            if (effRes.status === 'fulfilled') setEfficiencyRows(effRes.value);
          }
        }

      } catch (e) {
        console.error("Dashboard fetch error", e);
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    fetchDashboardData();
    return () => { isMounted = false; };
  }, [role]);

  // Derived metrics
  const activeVehicles = vehicles.filter(v => v.status && v.status.toUpperCase().includes('ACTIVE')).length;
  const inMaintenance = vehicles.filter(v => v.status && v.status.toUpperCase().includes('MAINTENANCE')).length;
  
  const today = new Date();
  const thirtyDaysFromNow = new Date();
  thirtyDaysFromNow.setDate(today.getDate() + 30);
  
  const complianceAlerts = compliance.filter(c => {
    const dates = [c.registration_expiry, c.emission_expiry, c.insurance_expiry];
    return dates.some(d => {
      if (!d) return true;
      const expiry = new Date(d);
      return expiry <= thirtyDaysFromNow;
    });
  }).length;

  const maintenanceOverdue = maintenance.filter(m => m.status === 'SCHEDULED' && m.date_scheduled && new Date(m.date_scheduled) < today).length;

  if (loading) {
    return <div style={{ padding: '2rem', textAlign: 'center', color: '#64748b' }}>Loading dashboard...</div>;
  }

  const showAdmin = role === 'Admin' || role === 'SuperAdmin';
  const showAccounts = role === 'Accounts' || role === 'SuperAdmin';
  const showManager = role === 'Manager' || role === 'SuperAdmin';
  const showDriver = role === 'Driver';

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Welcome back, {user?.name}</h1>
        <span className="status-badge badge-completed" style={{ fontSize: '1rem' }}>{role}</span>
      </div>
      
      <p style={{ color: '#64748b' }}>Here is your overview for today.</p>

      <div className="dashboard-grid">
        {/* Admin Widget */}
        {showAdmin && (
          <div className="widget-card">
            <div className="widget-header"><Car size={20} color="#0ea5e9" /> Fleet Operations</div>
            <div className="widget-content">
              <div className="metric-row">
                <span className="metric-label">Active Vehicles</span>
                <span className="metric-value success">{activeVehicles}</span>
              </div>
              <div className="metric-row">
                <span className="metric-label">In Maintenance</span>
                <span className="metric-value warning">{inMaintenance}</span>
              </div>
              <div className="metric-row">
                <span className="metric-label">Compliance Alerts</span>
                <span className={`metric-value ${complianceAlerts > 0 ? 'danger' : 'success'}`}>{complianceAlerts}</span>
              </div>
              <div className="metric-row">
                <span className="metric-label">Overdue Maintenance</span>
                <span className={`metric-value ${maintenanceOverdue > 0 ? 'danger' : 'success'}`}>{maintenanceOverdue}</span>
              </div>
            </div>
            <div className="widget-actions">
              <button className="secondary-btn" onClick={() => navigate('/vehicles')}>View Vehicles</button>
              <button className="secondary-btn" onClick={() => navigate('/compliance')}>Check Compliance</button>
            </div>
          </div>
        )}

        {/* Accounts Widget */}
        {showAccounts && (
          <div className="widget-card">
            <div className="widget-header"><DollarSign size={20} color="#16a34a" /> Financials & Approvals</div>
            <div className="widget-content">
              <div className="metric-row">
                <span className="metric-label">Pending Fuel Logs</span>
                <span className={`metric-value ${fuelPending > 0 ? 'warning' : 'success'}`}>{fuelPending}</span>
              </div>
              <div className="metric-row">
                <span className="metric-label">Processed Fuel (Total)</span>
                <span className="metric-value">—</span>
              </div>
            </div>
            <div className="widget-actions">
              <button className="primary-btn" onClick={() => navigate('/trips')}>Review Fuel Queue</button>
            </div>
          </div>
        )}

        {/* Manager Widget */}
        {showManager && (
          <div className="widget-card">
            <div className="widget-header"><TrendingUp size={20} color="#8b5cf6" /> Executive Oversight</div>
            <div className="widget-content">
              <div className="metric-row">
                <span className="metric-label">Disposal Requests</span>
                <span className={`metric-value ${disposalPending > 0 ? 'warning' : 'success'}`}>{disposalPending}</span>
              </div>
              <div className="metric-row">
                <span className="metric-label">TCO Threshold Alerts</span>
                <span className={`metric-value ${tcoAlerts.length > 0 ? 'danger' : 'success'}`}>{tcoAlerts.length}</span>
              </div>
            </div>
            <div className="widget-actions">
              <button className="primary-btn" onClick={() => navigate('/tco')}>View TCO Dashboard</button>
            </div>
          </div>
        )}

        {/* Driver Widget */}
        {showDriver && (
          <div className="widget-card">
            <div className="widget-header"><Car size={20} color="#0ea5e9" /> My Dashboard</div>
            <div className="widget-content">
              <div className="metric-row">
                <span className="metric-label">Assigned Vehicles</span>
                <span className="metric-value">{vehicles.length}</span>
              </div>
              <p style={{ fontSize: '0.875rem', color: '#64748b', marginTop: '1rem' }}>
                You have {vehicles.length} vehicle(s) assigned to you. Remember to log your trips and fuel entries regularly.
              </p>
            </div>
            <div className="widget-actions">
              <button className="primary-btn" onClick={() => navigate('/trips')}>Log Trip / Fuel</button>
            </div>
          </div>
        )}
      </div>

      {!showDriver && (tcoAnalytics || efficiencyRows.length > 0) && (
        <div className="dashboard-grid" style={{ marginTop: 'var(--space-6)' }}>
          {tcoAnalytics && <CostBreakdownDonut totals={tcoAnalytics.totals} />}
          <FuelEfficiencyLeaderboard rows={efficiencyRows} />
        </div>
      )}
    </div>
  );
}
