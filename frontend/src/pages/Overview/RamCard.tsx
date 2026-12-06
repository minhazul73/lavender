import React from 'react';
import { Link } from 'react-router-dom';
import { Activity } from 'lucide-react';
import type { LiveTelemetryData } from '../../api/types/device';
import { formatMemKb } from '../../utils/formatters';

export interface RamCardProps {
  ram?: LiveTelemetryData['ram'];
  ramPaths: { area: string; line: string };
}

export const RamCard: React.FC<RamCardProps> = ({ ram, ramPaths }) => {
  const hasRam = ram !== undefined && ram !== null;
  const ramTotal = ram?.total ?? 0;
  const ramUsed = ram?.used ?? 0;
  const ramAvail = ram?.available ?? ram?.free ?? 0;
  const ramPct = ram?.used_pct ?? 0;
  const ramSwapTotal = ram?.swap_total ?? 0;
  const ramSwapUsed = ram?.swap_used ?? 0;
  const ramCached = (ram?.cached ?? 0) + (ram?.buffers ?? 0);

  let secondaryLabel = '—';
  if (hasRam) {
    secondaryLabel = ramSwapTotal > 0
      ? `Swap: ${formatMemKb(ramSwapUsed)}`
      : `Cache: ${formatMemKb(ramCached)}`;
  }

  let barTone = '';
  if (ramPct > 85) {
    barTone = 'crit';
  } else if (ramPct > 70) {
    barTone = 'warn';
  }

  return (
    <section className="card card-ram" style={{ position: 'relative' }}>
      <div className="card-header">
        <span className="card-icon card-icon-ram">
          <Activity size={13} />
        </span>
        <span className="card-title">MEMORY</span>
        <span className="card-subtitle font-mono">—</span>
        <Link to="/processes" className="card-link" style={{ marginLeft: 'auto' }}>
          →
        </Link>
      </div>
      <div className="card-body">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '3px' }}>
            <span className="stat-main" style={{ color: 'var(--blue)' }}>
              {hasRam ? formatMemKb(ramUsed) : '—'}
            </span>
            {hasRam && (
              <span className="stat-sub font-mono" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                / {formatMemKb(ramTotal)}
              </span>
            )}
          </div>
          <span
            className="stat-sub font-mono"
            style={{ fontWeight: 700, color: 'var(--blue)', fontSize: '13px' }}
          >
            {hasRam ? `${ramPct.toFixed(0)}%` : '—'}
          </span>
        </div>
        <div className="progress-bar-outer" style={{ margin: '8px 0' }}>
          <div
            className={`progress-bar-inner ${barTone}`}
            style={{ width: `${hasRam ? Math.min(100, Math.max(0, ramPct)) : 0}%` }}
          />
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span className="stat-sub">{hasRam ? `${formatMemKb(ramAvail)} free` : '—'}</span>
          <span className="stat-sub font-mono" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
            {secondaryLabel}
          </span>
        </div>
        <svg className="sparkline" id="sparkline-ram" viewBox="0 0 100 32" preserveAspectRatio="none">
          <defs>
            <linearGradient id="grad-ram" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--blue)" stopOpacity={0.35} />
              <stop offset="100%" stopColor="var(--blue)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <path className="sparkline-area" d={ramPaths.area} fill="url(#grad-ram)" />
          <path className="sparkline-line" d={ramPaths.line} strokeWidth={1.2} />
        </svg>
      </div>
    </section>
  );
};
