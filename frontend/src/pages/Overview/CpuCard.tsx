import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { Cpu } from 'lucide-react';
import type { LiveTelemetryData } from '../../api/types/device';
import { useSmoothCoreSparkline } from '../../hooks/useSmoothSparkline';

export function getCoreUsageClass(usageVal: number): string {
  if (usageVal > 85) return ' crit';
  if (usageVal > 70) return ' warn';
  return '';
}

export function getLoadColor(cpuLoad5: number): string {
  if (cpuLoad5 > 7) return 'var(--red)';
  if (cpuLoad5 > 3) return 'var(--yellow)';
  return 'inherit';
}

export function getFallbackCoreUsage(coreIndex: number): number {
  if (coreIndex === 7) return 28.6;
  if (coreIndex === 2) return 5.3;
  if (coreIndex === 4 || coreIndex === 5) return 3.7;
  return 0;
}

const CpuCoreMicroTile: React.FC<{
  coreIndex: number;
  usageVal: number;
  buffer: number[];
}> = React.memo(({ coreIndex, usageVal, buffer }) => {
  const sparkPoints = useSmoothCoreSparkline(buffer, 80, 24, 400);
  const cls = getCoreUsageClass(usageVal);

  return (
    <div className="cpu-core">
      <div className="cpu-core-label">CPU{coreIndex}</div>
      <svg className="cpu-core-spark" viewBox="0 0 80 24" preserveAspectRatio="none">
        <path d={sparkPoints} strokeWidth="1.5" fill="none" style={{ willChange: 'd' }} />
      </svg>
      <div className={`cpu-core-value${cls}`}>{usageVal.toFixed(1)}%</div>
    </div>
  );
});

export interface CpuCardProps {
  cpu?: LiveTelemetryData['cpu'];
  coreBuffers: Record<number, number[]>;
}

export const CpuCard: React.FC<CpuCardProps> = ({ cpu, coreBuffers }) => {
  const cpuCount = cpu?.count || 8;
  const cpuLoad5 = cpu?.load5 ?? 0.65;
  const cpuFreqStr = useMemo(() => {
    if (cpu?.cpus && cpu.cpus.length > 0 && cpu.cpus[0].frequency_mhz !== null) {
      return `${cpu.cpus[0].frequency_mhz.toFixed(0)} MHz`;
    }
    return 'N/A';
  }, [cpu?.cpus]);

  const perCoreUsage = cpu?.per_core_usage;

  return (
    <section className="card card-cpu" style={{ position: 'relative' }}>
      <div className="card-header">
        <div className="card-header-left">
          <span className="card-icon card-icon-cpu">
            <Cpu size={13} />
          </span>
          <span className="card-title">CPU</span>
        </div>
        <div className="card-header-right">
          <span
            className="card-subtitle font-mono"
            id="cpu-load"
            style={{
              fontSize: '12px',
              color: getLoadColor(cpuLoad5),
              fontWeight: 600,
            }}
          >
            {cpuLoad5.toFixed(2)}
          </span>
          <Link to="/processes" className="card-link">
            Processes →
          </Link>
        </div>
      </div>
      <div className="card-body">
        <div className="cpu-cores-grid" id="cpu-cores-grid">
          {Array.from({ length: cpuCount }).map((_, i) => {
            const coreUsageObj = perCoreUsage?.find((c) => c.core === i);
            const usageVal = coreUsageObj?.usage ?? getFallbackCoreUsage(i);
            const buf = coreBuffers[i] || [usageVal, usageVal];

            return (
              <CpuCoreMicroTile
                key={i}
                coreIndex={i}
                usageVal={usageVal}
                buffer={buf}
              />
            );
          })}
        </div>
        <div style={{ display: 'flex', gap: '16px', alignItems: 'center', marginTop: '10px' }}>
          <div className="stat-sub">{cpuCount} Cores</div>
          <div className="stat-sub font-mono" style={{ fontFamily: "'JetBrains Mono', monospace" }}>
            {cpuFreqStr}
          </div>
        </div>
      </div>
    </section>
  );
};
