import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { CpuCard } from './CpuCard';
import { LogsCard } from './LogsCard';
import { StorageCard } from './StorageCard';
import {
  getCoreUsageClass,
  getFallbackCoreUsage,
  getLoadColor,
  getLogDotColor,
  getStorageBarClass,
} from '../../utils/overview';

describe('CpuCard helpers', () => {
  it('maps core usage percentages to expected class suffixes', () => {
    expect(getCoreUsageClass(90)).toBe(' crit');
    expect(getCoreUsageClass(85)).toBe(' warn');
    expect(getCoreUsageClass(75)).toBe(' warn');
    expect(getCoreUsageClass(70)).toBe('');
    expect(getCoreUsageClass(20)).toBe('');
  });

  it('maps 5m load averages to expected colors', () => {
    expect(getLoadColor(8.5)).toBe('var(--red)');
    expect(getLoadColor(7)).toBe('var(--yellow)');
    expect(getLoadColor(4.2)).toBe('var(--yellow)');
    expect(getLoadColor(3)).toBe('inherit');
    expect(getLoadColor(0.5)).toBe('inherit');
  });

  it('returns fallback core usage values', () => {
    expect(getFallbackCoreUsage(7)).toBe(28.6);
    expect(getFallbackCoreUsage(2)).toBe(5.3);
    expect(getFallbackCoreUsage(4)).toBe(3.7);
    expect(getFallbackCoreUsage(5)).toBe(3.7);
    expect(getFallbackCoreUsage(0)).toBe(0);
  });

  it('renders CPU load color and core threshold classes', () => {
    const { container } = render(
      <MemoryRouter>
        <CpuCard
          cpu={{
            count: 3,
            load5: 8.1,
            per_core_usage: [
              { core: 0, usage: 92 },
              { core: 1, usage: 76 },
              { core: 2, usage: 12 },
            ],
            cpus: [{ core: 0, frequency_mhz: 2200 }],
          }}
          coreBuffers={{}}
        />
      </MemoryRouter>
    );

    expect(screen.getByText('8.10')).toHaveStyle({ color: 'var(--red)' });
    expect(container.querySelector('.cpu-core-value.crit')).toHaveTextContent('92.0%');
    expect(container.querySelector('.cpu-core-value.warn')).toHaveTextContent('76.0%');
    expect(screen.getByText('2200 MHz')).toBeInTheDocument();
  });
});

describe('LogsCard helpers', () => {
  it('maps log levels to expected dot colors', () => {
    expect(getLogDotColor('error')).toBe('var(--red)');
    expect(getLogDotColor('warning')).toBe('var(--yellow)');
    expect(getLogDotColor('info')).toBe('var(--green)');
  });

  it('renders dot colors matching log levels', () => {
    const { container } = render(
      <MemoryRouter>
        <LogsCard
          recentLogs={[
            { timestamp: '10:00:00', service: 'svc', message: 'boom', level: 'error' },
            { timestamp: '10:00:01', service: 'svc', message: 'careful', level: 'warning' },
            { timestamp: '10:00:02', service: 'svc', message: 'ok', level: 'info' },
          ]}
        />
      </MemoryRouter>
    );

    const dots = container.querySelectorAll('.log-dot');
    expect(dots).toHaveLength(3);
    expect(dots[0]).toHaveStyle({ background: 'var(--red)' });
    expect(dots[1]).toHaveStyle({ background: 'var(--yellow)' });
    expect(dots[2]).toHaveStyle({ background: 'var(--green)' });
  });
});

describe('StorageCard helpers', () => {
  it('maps disk percentages to expected bar classes', () => {
    expect(getStorageBarClass(95)).toBe(' crit');
    expect(getStorageBarClass(90)).toBe(' warn');
    expect(getStorageBarClass(85)).toBe(' warn');
    expect(getStorageBarClass(80)).toBe('');
    expect(getStorageBarClass(40)).toBe('');
  });

  it('renders critical and warning storage bars', () => {
    const { container } = render(
      <MemoryRouter>
        <StorageCard
          disks={[
            { mount_point: '/', size: '100G', used: '95G', available: '5G', use_percent: '95%' },
            { mount_point: '/data', size: '100G', used: '85G', available: '15G', use_percent: '85%' },
          ]}
        />
      </MemoryRouter>
    );

    expect(container.querySelector('.store-mount-bar.crit')).toBeInTheDocument();
    expect(container.querySelector('.store-mount-bar.warn')).toBeInTheDocument();
  });
});
