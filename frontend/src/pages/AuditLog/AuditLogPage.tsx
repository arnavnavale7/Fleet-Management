import React, { useEffect, useState, useCallback } from 'react';
import { getAuditLogs, type AuditLogEntry } from '../../api/auditLog';
import '../shared.css';
import './AuditLog.css';

const PAGE_SIZE = 25;

const ACTION_COLORS: Record<string, string> = {
  'vehicle.create': '#0ea5e9',
  'vehicle.update': '#8b5cf6',
  'trip.create': '#16a34a',
  'fuel.create': '#f59e0b',
  'fuel.approve': '#16a34a',
  'fuel.reject': '#dc2626',
  'maintenance.schedule': '#0ea5e9',
  'maintenance.complete': '#16a34a',
  'compliance.update': '#8b5cf6',
  'disposal.request': '#f59e0b',
  'disposal.approve': '#16a34a',
  'disposal.reject': '#dc2626',
  'disposal.finalize': '#0ea5e9',
};

function actionColor(action: string): string {
  for (const [key, color] of Object.entries(ACTION_COLORS)) {
    if (action.toLowerCase().includes(key.split('.')[1])) return color;
  }
  return '#64748b';
}

function entityBadgeColor(entityType: string): string {
  const map: Record<string, string> = {
    Vehicle: '#0ea5e9',
    Trip: '#16a34a',
    FuelEntry: '#f59e0b',
    Maintenance: '#8b5cf6',
    Compliance: '#6366f1',
    Disposal: '#f43f5e',
    User: '#64748b',
  };
  return map[entityType] || '#64748b';
}

function formatTs(ts: string): string {
  const d = new Date(ts);
  return d.toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  });
}

interface DiffViewerProps {
  before: Record<string, any> | null;
  after: Record<string, any> | null;
}

function DiffViewer({ before, after }: DiffViewerProps) {
  if (!before && !after) return null;

  const allKeys = Array.from(new Set([
    ...Object.keys(before || {}),
    ...Object.keys(after || {}),
  ]));

  const changedKeys = allKeys.filter(k => {
    const b = JSON.stringify(before?.[k]);
    const a = JSON.stringify(after?.[k]);
    return b !== a;
  });

  const displayKeys = before ? changedKeys : allKeys;

  return (
    <div className="diff-viewer">
      {displayKeys.length === 0 && (
        <span className="diff-no-changes">No field changes detected.</span>
      )}
      {displayKeys.map(key => {
        const bVal = before?.[key];
        const aVal = after?.[key];
        const changed = JSON.stringify(bVal) !== JSON.stringify(aVal);
        return (
          <div key={key} className={`diff-row ${changed ? 'diff-changed' : ''}`}>
            <span className="diff-key">{key}</span>
            {before && (
              <span className="diff-before">{bVal !== undefined ? JSON.stringify(bVal) : '—'}</span>
            )}
            {before && after && <span className="diff-arrow">→</span>}
            {after && (
              <span className="diff-after">{aVal !== undefined ? JSON.stringify(aVal) : '—'}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}

export default function AuditLogPage() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(0);
  const [expanded, setExpanded] = useState<string | null>(null);

  // Filters
  const [filterAction, setFilterAction] = useState('');
  const [filterEntityType, setFilterEntityType] = useState('');
  const [filterEntityId, setFilterEntityId] = useState('');
  const [filterActorId, setFilterActorId] = useState('');
  const [activeFilters, setActiveFilters] = useState({
    action: '', entity_type: '', entity_id: '', actor_user_id: '',
  });

  const loadLogs = useCallback(async (filters: typeof activeFilters, currentPage: number) => {
    setLoading(true);
    try {
      const res = await getAuditLogs({
        action: filters.action || undefined,
        entity_type: filters.entity_type || undefined,
        entity_id: filters.entity_id || undefined,
        actor_user_id: filters.actor_user_id || undefined,
        skip: currentPage * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setLogs(res.logs);
      setTotal(res.total);
    } catch (e) {
      console.error('Failed to load audit logs', e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadLogs(activeFilters, page);
  }, [activeFilters, page, loadLogs]);

  const handleApplyFilters = () => {
    setPage(0);
    setActiveFilters({
      action: filterAction,
      entity_type: filterEntityType,
      entity_id: filterEntityId,
      actor_user_id: filterActorId,
    });
  };

  const handleClearFilters = () => {
    setFilterAction(''); setFilterEntityType('');
    setFilterEntityId(''); setFilterActorId('');
    setPage(0);
    setActiveFilters({ action: '', entity_type: '', entity_id: '', actor_user_id: '' });
  };

  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">Audit Log</h1>
        <span className="status-badge badge-active">{total.toLocaleString('en-IN')} entries</span>
      </div>
      <p style={{ color: '#64748b', marginBottom: '1.5rem' }}>
        Immutable, append-only record of every state-changing action in the system (FR-AU-01).
        SuperAdmin access only.
      </p>

      {/* Filters */}
      <div className="audit-filters">
        <input
          className="form-input"
          placeholder="Filter by action (e.g. vehicle.create)"
          value={filterAction}
          onChange={e => setFilterAction(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && handleApplyFilters()}
        />
        <select
          className="form-input"
          value={filterEntityType}
          onChange={e => setFilterEntityType(e.target.value)}
        >
          <option value="">All entity types</option>
          <option>Vehicle</option>
          <option>Trip</option>
          <option>FuelEntry</option>
          <option>Maintenance</option>
          <option>Compliance</option>
          <option>Disposal</option>
          <option>User</option>
        </select>
        <input
          className="form-input"
          placeholder="Filter by entity ID"
          value={filterEntityId}
          onChange={e => setFilterEntityId(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && handleApplyFilters()}
        />
        <input
          className="form-input"
          placeholder="Filter by actor user ID"
          value={filterActorId}
          onChange={e => setFilterActorId(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && handleApplyFilters()}
        />
        <button className="primary-btn" onClick={handleApplyFilters}>Apply</button>
        <button className="secondary-btn" onClick={handleClearFilters}>Clear</button>
      </div>

      {/* Table */}
      {loading ? (
        <div className="loading-state">Loading audit logs...</div>
      ) : logs.length === 0 ? (
        <div className="empty-state">No audit log entries match your filters.</div>
      ) : (
        <div className="audit-table-wrapper">
          <table className="audit-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Action</th>
                <th>Entity Type</th>
                <th>Entity ID</th>
                <th>Actor ID</th>
                <th>IP Address</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {logs.map(log => (
                <React.Fragment key={log.audit_log_id}>
                  <tr
                    className={`audit-row ${expanded === log.audit_log_id ? 'audit-row-expanded' : ''}`}
                    onClick={() => setExpanded(expanded === log.audit_log_id ? null : log.audit_log_id)}
                  >
                    <td className="audit-ts">{formatTs(log.timestamp)}</td>
                    <td>
                      <span
                        className="audit-action-badge"
                        style={{ backgroundColor: actionColor(log.action) + '20', color: actionColor(log.action) }}
                      >
                        {log.action}
                      </span>
                    </td>
                    <td>
                      <span
                        className="audit-entity-badge"
                        style={{ backgroundColor: entityBadgeColor(log.entity_type) + '20', color: entityBadgeColor(log.entity_type) }}
                      >
                        {log.entity_type}
                      </span>
                    </td>
                    <td className="audit-id">{log.entity_id.slice(0, 8)}…</td>
                    <td className="audit-id">{log.actor_user_id ? log.actor_user_id.slice(0, 8) + '…' : '—'}</td>
                    <td className="audit-ip">{log.ip_address || '—'}</td>
                    <td>
                      <button className="audit-expand-btn">
                        {expanded === log.audit_log_id ? '▲ Hide' : '▼ View'}
                      </button>
                    </td>
                  </tr>
                  {expanded === log.audit_log_id && (
                    <tr className="audit-detail-row">
                      <td colSpan={7}>
                        <div className="audit-detail">
                          <div className="audit-detail-meta">
                            <span><strong>Full Entity ID:</strong> {log.entity_id}</span>
                            <span><strong>Full Actor ID:</strong> {log.actor_user_id || '—'}</span>
                            <span><strong>Audit Log ID:</strong> {log.audit_log_id}</span>
                            {log.remarks && <span><strong>Remarks:</strong> {log.remarks}</span>}
                          </div>
                          <div className="audit-diff-section">
                            <strong>State Changes:</strong>
                            <DiffViewer before={log.before_state} after={log.after_state} />
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="pagination">
          <button
            className="secondary-btn"
            onClick={() => setPage(p => Math.max(0, p - 1))}
            disabled={page === 0}
          >← Prev</button>
          <span className="pagination-info">Page {page + 1} of {totalPages} ({total} entries)</span>
          <button
            className="secondary-btn"
            onClick={() => setPage(p => Math.min(totalPages - 1, p + 1))}
            disabled={page >= totalPages - 1}
          >Next →</button>
        </div>
      )}
    </div>
  );
}
