import React from 'react';
import { getEnergyDisplay, type BatteryData, type VoltageInfo } from './batteryUtils';

export interface BatteryMetricsGridProps {
  batt?: BatteryData | null;
  voltageInfo: VoltageInfo;
}

export const BatteryMetricsGrid: React.FC<BatteryMetricsGridProps> = ({ batt, voltageInfo }) => {
  const { volt, minV, maxV, voltPct } = voltageInfo;
  const healthText = batt?.health || 'Good';
  const healthColor = healthText.toLowerCase().includes('good') ? '#34d399' : '#f87171';

  return (
    <div className="batt-stats-grid" style={{ marginTop: '8px' }}>
      <div className="batt-stat-tile batt-tile-voltage">
        <div className="batt-volt-header">
          <span className="batt-stat-label batt-volt-label">
            <svg
              aria-hidden="true"
              width="10"
              height="10"
              viewBox="0 0 24 24"
              fill="currentColor"
              style={{ verticalAlign: '-1px', marginRight: '2px', color: '#38bdf8' }}
            >
              <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
            </svg>
            Voltage
          </span>
          <span className="batt-volt-range font-mono">
            {minV}–{maxV}V
          </span>
        </div>
        <div className="batt-volt-value-wrap">
          <span className="batt-stat-val batt-volt-val font-mono">
            {volt !== null ? `${volt.toFixed(2)} V` : '3.90 V'}
          </span>
        </div>
        <div className="batt-volt-meter-track" title="Voltage Range">
          <div className="batt-volt-meter-fill" style={{ width: `${voltPct.toFixed(0)}%` }} />
        </div>
      </div>

      <div className="batt-stat-tile batt-tile-health">
        <span className="batt-stat-label">Health</span>
        <span className="batt-stat-val font-mono" id="batt-health-val" style={{ color: healthColor }}>
          {healthText}
        </span>
      </div>

      <div className="batt-stat-tile batt-tile-energy">
        <span className="batt-stat-label">Energy</span>
        <span className="batt-stat-val font-mono">{getEnergyDisplay(batt)}</span>
      </div>

      <div className="batt-stat-tile batt-tile-technology">
        <span className="batt-stat-label">Tech</span>
        <span className="batt-stat-val font-mono">{batt?.technology || 'Li-poly'}</span>
      </div>
    </div>
  );
};
