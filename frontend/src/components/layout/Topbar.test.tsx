import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Topbar } from './Topbar';

vi.mock('../../context/AuthContext', () => ({
  useAuth: () => ({
    session: null,
    logout: vi.fn(),
    isElevated: false,
    dropElevation: vi.fn(),
    openElevationModal: vi.fn(),
  }),
}));

describe('Topbar', () => {
  it('renders SSE status indicator colors for connected, connecting, and disconnected', () => {
    const { container, rerender } = render(
      <MemoryRouter>
        <Topbar title="Overview" sseStatus="connected" />
      </MemoryRouter>
    );
    expect(container.querySelector('.status-indicator')).toHaveStyle({ background: 'var(--green)' });
    expect(screen.getByText('Live')).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <Topbar title="Overview" sseStatus="connecting" />
      </MemoryRouter>
    );
    expect(container.querySelector('.status-indicator')).toHaveStyle({ background: 'var(--yellow)' });
    expect(screen.getByText('connecting')).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <Topbar title="Overview" sseStatus="disconnected" />
      </MemoryRouter>
    );
    expect(container.querySelector('.status-indicator')).toHaveStyle({ background: 'var(--red)' });
    expect(screen.getByText('disconnected')).toBeInTheDocument();
  });

  it('calls onToggleSidebar when menu button is clicked', () => {
    const onToggleSidebar = vi.fn();
    const { container } = render(
      <MemoryRouter>
        <Topbar title="Network" onToggleSidebar={onToggleSidebar} />
      </MemoryRouter>
    );
    const btn = container.querySelector('.mobile-menu-btn');
    expect(btn).toBeInTheDocument();
    fireEvent.click(btn!);
    expect(onToggleSidebar).toHaveBeenCalledTimes(1);
  });
});
