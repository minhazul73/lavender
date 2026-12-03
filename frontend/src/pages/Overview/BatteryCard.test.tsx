import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BatteryCard } from './BatteryCard';
import {
  computeVoltageRange,
  getBatteryBadgeInfo,
  getBatteryTimeInfo,
  getGaugeFillClass,
} from './batteryUtils';

describe('BatteryCard', () => {
  it('renders charging state with positive rate, time to full, and energy_full', () => {
    render(
      <BatteryCard
        battery={{
          percentage: 88,
          state: 'charging',
          charging: true,
          voltage: 4.18,
          energy_rate: 12.5,
          time_to_full: 1800,
          energy_full: 42.3,
          health: 'Good',
          technology: 'Li-ion',
        }}
      />
    );

    expect(screen.getByText('88%')).toBeInTheDocument();
    expect(screen.getByText('⚡ Charging')).toBeInTheDocument();
    expect(screen.getByText('Charge Rate')).toBeInTheDocument();
    expect(screen.getByText('+12.50 W')).toBeInTheDocument();
    expect(screen.getByText('Time to Full')).toBeInTheDocument();
    expect(screen.getByText('4.18 V')).toBeInTheDocument();
    expect(screen.getByText('42.3 Wh')).toBeInTheDocument();
    expect(screen.getByText('Li-ion')).toBeInTheDocument();
  });

  it('renders discharging state and warning/critical gauge classes', () => {
    const { container } = render(
      <BatteryCard
        battery={{
          percentage: 12,
          state: 'discharging',
          discharging: true,
          voltage: 11500,
          energy_rate: 8.2,
          energy: 9.4,
          health: 'Fair',
        }}
      />
    );

    expect(screen.getByText('⚡ Discharging')).toBeInTheDocument();
    expect(screen.getByText('Discharge Rate')).toBeInTheDocument();
    expect(screen.getByText('8.20 W')).toBeInTheDocument();
    expect(screen.getByText('11.50 V')).toBeInTheDocument();
    expect(screen.getByText('9.4 Wh')).toBeInTheDocument();
    expect(screen.getByText('Fair')).toBeInTheDocument();
    expect(container.querySelector('.batt-gauge-fill.crit')).not.toBeNull();
  });

  it('renders fallback defaults when battery prop is missing', () => {
    render(<BatteryCard />);

    expect(screen.getByText('No Battery')).toBeInTheDocument();
    expect(screen.getByText('75%')).toBeInTheDocument();
    expect(screen.getByText('1.77 W')).toBeInTheDocument();
    expect(screen.getByText('3.90 V')).toBeInTheDocument();
    expect(screen.getByText('14.8 Wh')).toBeInTheDocument();
  });
});

describe('batteryUtils', () => {
  it('computes voltage ranges across 1S to 4S packs', () => {
    expect(computeVoltageRange(4000)).toMatchObject({ volt: 4, minV: 3.4, maxV: 4.35 });
    expect(computeVoltageRange(7.8)).toMatchObject({ volt: 7.8, minV: 6.8, maxV: 8.7 });
    expect(computeVoltageRange(11.4)).toMatchObject({ volt: 11.4, minV: 10.2, maxV: 13.05 });
    expect(computeVoltageRange(15.2)).toMatchObject({ volt: 15.2, minV: 13.6, maxV: 17.4 });
  });

  it('derives badge, time, and gauge helpers for full and low states', () => {
    expect(
      getBatteryBadgeInfo({
        rawState: 'fully-charged',
        isCharging: false,
        isDischarging: false,
        isFull: true,
        battPct: 100,
      })
    ).toEqual({ badgeClass: 'badge-full', badgeText: 'Fully Charged' });

    expect(
      getBatteryTimeInfo(
        { isCharging: false, isDischarging: false, isFull: true, battPct: 100 },
        null,
        null
      )
    ).toEqual({ label: 'Status', value: 'On AC Power' });

    expect(getGaugeFillClass(true, 10)).toBe('charging');
    expect(getGaugeFillClass(false, 20)).toBe('warn');
    expect(getGaugeFillClass(false, 80)).toBe('');
  });
});
