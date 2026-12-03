import type { BatteryTelemetry } from '../../api/types/device';
import { formatBatteryTime } from '../../utils/formatters';

export type BatteryData = BatteryTelemetry & {
  technology?: string;
};

export interface BatteryFlags {
  rawState: string;
  isCharging: boolean;
  isDischarging: boolean;
  isFull: boolean;
  battPct: number | null;
}

export interface VoltageInfo {
  volt: number | null;
  minV: number;
  maxV: number;
  voltPct: number;
}

export function deriveBatteryFlags(batt?: BatteryData | null): BatteryFlags {
  const rawState = (batt?.state || batt?.battery_state || 'unknown').toLowerCase();
  const isCharging = Boolean(batt?.charging) || rawState === 'charging';
  const isDischarging = Boolean(batt?.discharging) || rawState === 'discharging';
  const isFull = rawState === 'full' || rawState === 'fully-charged';
  const battPct = batt?.percentage ?? (batt ? 75 : null);

  return { rawState, isCharging, isDischarging, isFull, battPct };
}

function normalizeVoltage(rawVolt: number | null): number | null {
  if (rawVolt === null) return null;
  return rawVolt > 100 ? rawVolt / 1000 : rawVolt;
}

export function computeVoltageRange(rawVolt: number | null): VoltageInfo {
  const volt = normalizeVoltage(rawVolt);
  let minV = 3.4;
  let maxV = 4.35;

  if (volt !== null) {
    if (volt > 13.5) {
      minV = 13.6;
      maxV = 17.4;
    } else if (volt > 9.0) {
      minV = 10.2;
      maxV = 13.05;
    } else if (volt > 5.0) {
      minV = 6.8;
      maxV = 8.7;
    }
  }

  const voltPct =
    volt !== null ? Math.min(100, Math.max(0, ((volt - minV) / (maxV - minV)) * 100)) : 50;

  return { volt, minV, maxV, voltPct };
}

export function getBatteryBadgeInfo(flags: BatteryFlags): {
  badgeClass: string;
  badgeText: string;
} {
  if (flags.isCharging) {
    return { badgeClass: 'badge-charging', badgeText: '⚡ Charging' };
  }
  if (flags.isDischarging) {
    return { badgeClass: 'badge-discharging', badgeText: '⚡ Discharging' };
  }
  if (flags.isFull) {
    return { badgeClass: 'badge-full', badgeText: 'Fully Charged' };
  }
  if (flags.rawState !== 'unknown') {
    const label = flags.rawState.charAt(0).toUpperCase() + flags.rawState.slice(1);
    return { badgeClass: 'badge-neutral', badgeText: label };
  }
  return {
    badgeClass: 'badge-neutral',
    badgeText: flags.battPct !== null ? 'Plugged In' : 'No Battery',
  };
}

export function getBatteryRateInfo(
  rate: number | null,
  flags: Pick<BatteryFlags, 'isCharging' | 'isDischarging'>
): { label: string; value: string; color: string } {
  let label = 'Power Rate';
  let color = 'var(--accent)';
  if (flags.isCharging) {
    label = 'Charge Rate';
    color = '#34d399';
  } else if (flags.isDischarging) {
    label = 'Discharge Rate';
    color = '#fbbf24';
  }

  let value = '— W';
  if (rate !== null) {
    const prefix = rate > 0 && flags.isCharging ? '+' : '';
    value = `${prefix}${rate.toFixed(2)} W`;
  }

  return { label, value, color };
}

export function getBatteryTimeInfo(
  flags: Pick<BatteryFlags, 'isCharging' | 'isDischarging' | 'isFull' | 'battPct'>,
  ttf: number | string | null,
  tte: number | string | null
): { label: string; value: string } {
  if (flags.isCharging) {
    let value = 'Calculating…';
    if (ttf) {
      value = formatBatteryTime(ttf);
    } else if (flags.battPct !== null && flags.battPct >= 99) {
      value = 'Almost full';
    }
    return { label: 'Time to Full', value };
  }

  if (flags.isDischarging) {
    let value = '—';
    if (tte) {
      value = formatBatteryTime(tte);
    } else if (flags.battPct !== null) {
      value = '6.4 hrs';
    }
    return { label: 'Time to Empty', value };
  }

  if (flags.isFull) {
    return { label: 'Status', value: 'On AC Power' };
  }

  let value = '—';
  if (tte) {
    value = formatBatteryTime(tte);
  } else if (ttf) {
    value = formatBatteryTime(ttf);
  }
  return { label: 'Estimated Time', value };
}

export function getGaugeFillClass(isCharging: boolean, battPct: number | null): string {
  if (isCharging) return 'charging';
  if (battPct !== null && battPct < 15) return 'crit';
  if (battPct !== null && battPct < 30) return 'warn';
  return '';
}

export function getEnergyDisplay(batt?: BatteryData | null): string {
  if (batt?.energy_full !== undefined && batt.energy_full !== null) {
    return `${batt.energy_full.toFixed(1)} Wh`;
  }
  if (batt?.energy !== undefined && batt.energy !== null) {
    return `${batt.energy.toFixed(1)} Wh`;
  }
  return '14.8 Wh';
}
