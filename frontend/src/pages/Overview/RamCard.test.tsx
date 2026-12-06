import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { RamCard } from './RamCard';

const emptyPaths = { area: '', line: '' };

describe('RamCard', () => {
  it('renders placeholder dashes when telemetry has not arrived yet', () => {
    render(
      <MemoryRouter>
        <RamCard ram={undefined} ramPaths={emptyPaths} />
      </MemoryRouter>
    );

    expect(screen.getByText('MEMORY')).toBeInTheDocument();
    expect(screen.queryByText('3.5 GB')).toBeNull();
    expect(screen.queryByText('76%')).toBeNull();
    expect(screen.queryByText(/Swap: 1\.0 GB/)).toBeNull();
    expect(screen.getAllByText('—').length).toBeGreaterThanOrEqual(4);
  });

  it('renders 0 kB swap when swap_total > 0 and swap_used is 0 (no falsy fallback)', () => {
    render(
      <MemoryRouter>
        <RamCard
          ram={{
            total: 3670016,
            used: 2040000,
            available: 1630016,
            used_pct: 55.6,
            swap_total: 5557452,
            swap_used: 0,
            cached: 1000000,
            buffers: 120000,
          }}
          ramPaths={emptyPaths}
        />
      </MemoryRouter>
    );

    expect(screen.getByText('1.9 GB')).toBeInTheDocument();
    expect(screen.getByText('/ 3.5 GB')).toBeInTheDocument();
    expect(screen.getByText('56%')).toBeInTheDocument();
    expect(screen.getByText('1.6 GB free')).toBeInTheDocument();
    expect(screen.getByText('Swap: 0 kB')).toBeInTheDocument();
    expect(screen.queryByText('Swap: 1.0 GB')).toBeNull();
  });

  it('renders Cache when swap_total is 0 and handles 0% usage cleanly', () => {
    render(
      <MemoryRouter>
        <RamCard
          ram={{
            total: 4194304,
            used: 0,
            available: 4194304,
            used_pct: 0,
            swap_total: 0,
            swap_used: 0,
            cached: 524288,
            buffers: 524288,
          }}
          ramPaths={emptyPaths}
        />
      </MemoryRouter>
    );

    expect(screen.getByText('0 kB')).toBeInTheDocument();
    expect(screen.getByText('0%')).toBeInTheDocument();
    expect(screen.getByText('Cache: 1.0 GB')).toBeInTheDocument();
  });

  it('applies warn and crit classes based on memory percentage thresholds', () => {
    const { container, rerender } = render(
      <MemoryRouter>
        <RamCard
          ram={{ total: 1000, used: 750, available: 250, used_pct: 75 }}
          ramPaths={emptyPaths}
        />
      </MemoryRouter>
    );
    expect(container.querySelector('.progress-bar-inner.warn')).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <RamCard
          ram={{ total: 1000, used: 900, available: 100, used_pct: 90 }}
          ramPaths={emptyPaths}
        />
      </MemoryRouter>
    );
    expect(container.querySelector('.progress-bar-inner.crit')).toBeInTheDocument();
  });
});
