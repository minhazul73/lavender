import React from 'react';
import { Battery } from 'lucide-react';
import { BatteryMetricsGrid } from './BatteryMetricsGrid';
import { BatteryStatusBadge } from './BatteryStatusBadge';
import {
  computeVoltageRange,
  deriveBatteryFlags,
  getBatteryBadgeInfo,
  getBatteryRateInfo,
  getBatteryTimeInfo,
  getGaugeFillClass,
  type BatteryData,
} from './batteryUtils';

export interface BatteryCardProps {
  battery?: BatteryData | null;
}

export const BatteryCard: React.FC<BatteryCardProps> = ({ battery: batt }) => {
  const flags = deriveBatteryFlags(batt);
  const voltageInfo = computeVoltageRange(batt?.voltage ?? null);
  const { badgeClass, badgeText } = getBatteryBadgeInfo(flags);
  const rateInfo = getBatteryRateInfo(batt?.energy_rate ?? null, flags);
  const timeInfo = getBatteryTimeInfo(
    flags,
    batt?.time_to_full ?? null,
    batt?.time_to_empty ?? null
  );
  const displayPct = flags.battPct !== null ? flags.battPct : 75;
  const gaugeClass = getGaugeFillClass(flags.isCharging, flags.battPct);

  return (
    <section className="card card-battery" style={{ position: 'relative' }}>
      <div className="card-header">
        <span className="card-icon card-icon-batt">
          <Battery size={13} />
        </span>
        <span className="card-title">BATTERY</span>
        <BatteryStatusBadge badgeClass={badgeClass} badgeText={badgeText} />
      </div>
      <div className="card-body">
        <div className="batt-hero-section">
          <div className="batt-hero-left">
            <div className="batt-pct-wrap">
              <span className="batt-pct-val">{`${displayPct}%`}</span>
            </div>
            <div className="batt-gauge-container" title="Battery Charge Level">
              <div className="batt-gauge-track">
                <div
                  className={`batt-gauge-fill ${gaugeClass}`}
                  style={{ width: `${Math.min(100, displayPct)}%` }}
                />
              </div>
              <div className="batt-gauge-cap" />
            </div>
          </div>
          <div className="batt-hero-right">
            <div className="batt-rate-card">
              <span className="batt-meta-label">{rateInfo.label}</span>
              <span className="batt-meta-val font-mono" style={{ color: rateInfo.color }}>
                {rateInfo.value !== '— W' ? rateInfo.value : '1.77 W'}
              </span>
            </div>
            <div className="batt-time-card">
              <span className="batt-meta-label">{timeInfo.label}</span>
              <span className="batt-meta-val font-mono">
                {timeInfo.value !== '—' ? timeInfo.value : '6.4 hrs'}
              </span>
            </div>
          </div>
        </div>

        <BatteryMetricsGrid batt={batt} voltageInfo={voltageInfo} />
      </div>
    </section>
  );
};
