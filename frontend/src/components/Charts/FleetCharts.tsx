import React from 'react';
import { type FleetTcoAnalytics, type FuelEfficiencyRow } from '../../api/phase2';

interface DonutSegment {
  label: string;
  value: number;
  color: string;
}

export function CostBreakdownDonut({
  totals,
  title = 'Fleet Cost Breakdown',
}: {
  totals: FleetTcoAnalytics['totals'];
  title?: string;
}) {
  const segments: DonutSegment[] = [
    { label: 'Purchase', value: totals.purchase_cost, color: '#1d4ed8' },
    { label: 'Fuel (YTD)', value: totals.fuel_cost_ytd, color: '#0f766e' },
    { label: 'Maintenance', value: totals.maintenance_cost_ytd, color: '#d97706' },
    { label: 'Insurance', value: totals.insurance_cost_ytd, color: '#6366f1' },
  ];

  const sum = segments.reduce((acc, s) => acc + s.value, 0);
  const radius = 54;
  const circumference = 2 * Math.PI * radius;

  let accumulated = 0;

  return (
    <div
      style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-md)',
        padding: 'var(--space-5)',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      <h3 style={{ margin: '0 0 16px', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
        {title}
      </h3>

      {sum <= 0 ? (
        <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem', padding: '1.5rem 0', textAlign: 'center' }}>
          No cost data recorded yet.
        </p>
      ) : (
        <div style={{ display: 'flex', alignItems: 'center', gap: '24px', flexWrap: 'wrap' }}>
          <div style={{ position: 'relative', width: 140, height: 140, flexShrink: 0 }}>
            <svg width="140" height="140" viewBox="0 0 140 140" style={{ transform: 'rotate(-90deg)' }}>
              <circle cx="70" cy="70" r={radius} fill="none" stroke="#f1f5f9" strokeWidth="18" />
              {segments.map((seg) => {
                if (seg.value <= 0) return null;
                const pct = seg.value / sum;
                const dash = pct * circumference;
                const offset = -accumulated * circumference;
                accumulated += pct;
                return (
                  <circle
                    key={seg.label}
                    cx="70"
                    cy="70"
                    r={radius}
                    fill="none"
                    stroke={seg.color}
                    strokeWidth="18"
                    strokeDasharray={`${dash} ${circumference - dash}`}
                    strokeDashoffset={offset}
                  />
                );
              })}
            </svg>
            <div
              style={{
                position: 'absolute',
                inset: 0,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                textAlign: 'center',
              }}
            >
              <span style={{ fontSize: '0.6875rem', color: 'var(--text-muted)', fontWeight: 600 }}>TOTAL TCO</span>
              <span style={{ fontSize: '0.9375rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                ₹{Math.round(totals.tco).toLocaleString('en-IN')}
              </span>
            </div>
          </div>

          <div style={{ flex: 1, minWidth: 180, display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {segments.map((seg) => {
              const pct = sum > 0 ? Math.round((seg.value / sum) * 100) : 0;
              return (
                <div key={seg.label} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.875rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ width: 10, height: 10, borderRadius: 3, background: seg.color, display: 'inline-block' }} />
                    <span style={{ color: 'var(--text-secondary)', fontWeight: 500 }}>{seg.label}</span>
                  </div>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)', fontVariantNumeric: 'tabular-nums' }}>
                    ₹{Math.round(seg.value).toLocaleString('en-IN')} ({pct}%)
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export function VehicleTcoBarChart({
  vehicles,
}: {
  vehicles: FleetTcoAnalytics['vehicles'];
}) {
  const sorted = [...vehicles].sort((a, b) => b.tco - a.tco).slice(0, 6);
  const maxTco = Math.max(...sorted.map((v) => v.tco), 1);

  return (
    <div
      style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-md)',
        padding: 'var(--space-5)',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      <h3 style={{ margin: '0 0 16px', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
        TCO Comparison by Vehicle
      </h3>
      {sorted.length === 0 ? (
        <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem', padding: '1.5rem 0', textAlign: 'center' }}>
          No vehicles found.
        </p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {sorted.map((v) => {
            const widthPct = Math.max(4, Math.round((v.tco / maxTco) * 100));
            return (
              <div key={v.vehicle_id}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8125rem', marginBottom: 4 }}>
                  <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{v.registration_no}</span>
                  <span style={{ fontWeight: 600, color: 'var(--text-secondary)', fontVariantNumeric: 'tabular-nums' }}>
                    ₹{Math.round(v.tco).toLocaleString('en-IN')}
                  </span>
                </div>
                <div style={{ height: 8, background: 'var(--bg-muted)', borderRadius: 999, overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${widthPct}%`,
                      height: '100%',
                      background: 'var(--accent)',
                      borderRadius: 999,
                      transition: 'width 300ms ease',
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function FuelEfficiencyLeaderboard({
  rows,
}: {
  rows: FuelEfficiencyRow[];
}) {
  const sorted = [...rows].sort((a, b) => (b.avg_kmpl ?? 0) - (a.avg_kmpl ?? 0));
  const maxKmpl = Math.max(...sorted.map((r) => r.avg_kmpl ?? 0), 1);

  return (
    <div
      style={{
        background: 'var(--bg-surface)',
        border: '1px solid var(--border-subtle)',
        borderRadius: 'var(--radius-md)',
        padding: 'var(--space-5)',
        boxShadow: 'var(--shadow-sm)',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          Fuel Efficiency Leaderboard (km/L)
        </h3>
        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)', fontWeight: 600 }}>
          {sorted.length} vehicle{sorted.length === 1 ? '' : 's'}
        </span>
      </div>

      {sorted.length === 0 ? (
        <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem', padding: '1.5rem 0', textAlign: 'center' }}>
          Approve fuel entries and log trips to see km/L rankings.
        </p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {sorted.map((r, idx) => {
            const kmpl = r.avg_kmpl ?? 0;
            const widthPct = kmpl > 0 ? Math.max(6, Math.round((kmpl / maxKmpl) * 100)) : 0;
            const barColor = idx === 0 && kmpl > 0 ? '#16a34a' : kmpl > 0 && kmpl < 5 && r.total_fuel_litres > 0 ? '#dc2626' : '#0f766e';
            return (
              <div key={r.vehicle_id}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8125rem', marginBottom: 4 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span
                      style={{
                        width: 22,
                        height: 22,
                        borderRadius: 6,
                        background: idx === 0 && kmpl > 0 ? '#dcfce7' : 'var(--bg-muted)',
                        color: idx === 0 && kmpl > 0 ? '#166534' : 'var(--text-secondary)',
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      #{idx + 1}
                    </span>
                    <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>{r.registration_no}</span>
                    <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
                      ({r.total_distance_km} km / {r.total_fuel_litres} L)
                    </span>
                  </div>
                  <span style={{ fontWeight: 700, color: barColor, fontVariantNumeric: 'tabular-nums' }}>
                    {r.avg_kmpl !== null ? `${kmpl.toFixed(2)} km/L` : 'N/A'}
                  </span>
                </div>
                <div style={{ height: 8, background: 'var(--bg-muted)', borderRadius: 999, overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${widthPct}%`,
                      height: '100%',
                      background: barColor,
                      borderRadius: 999,
                      transition: 'width 300ms ease',
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
