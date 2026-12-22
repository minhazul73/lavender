import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { UserChip } from './UserChip';
import { useAuth } from '../../context/AuthContext';

vi.mock('../../context/AuthContext', () => ({
  useAuth: vi.fn(),
}));

const mockUseAuth = useAuth as ReturnType<typeof vi.fn>;

describe('UserChip', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Sign In link when unauthenticated', () => {
    mockUseAuth.mockReturnValue({
      session: null,
      logout: vi.fn(),
      isElevated: false,
      dropElevation: vi.fn(),
      openElevationModal: vi.fn(),
    });
    render(
      <MemoryRouter>
        <UserChip />
      </MemoryRouter>
    );
    expect(screen.getByText('Sign In')).toBeInTheDocument();
  });

  it('shows Admin badge and Turn off button for elevated non-root user', () => {
    const dropElevation = vi.fn();
    mockUseAuth.mockReturnValue({
      session: { username: 'alice', uid: 1000, can_elevate: true },
      logout: vi.fn(),
      isElevated: true,
      dropElevation,
      openElevationModal: vi.fn(),
    });
    render(
      <MemoryRouter>
        <UserChip />
      </MemoryRouter>
    );
    expect(screen.getByText('Admin')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Turn off' }));
    expect(dropElevation).toHaveBeenCalledTimes(1);
  });

  it('hides Turn off button for elevated root user', () => {
    mockUseAuth.mockReturnValue({
      session: { username: 'root', uid: 0, can_elevate: true },
      logout: vi.fn(),
      isElevated: true,
      dropElevation: vi.fn(),
      openElevationModal: vi.fn(),
    });
    render(
      <MemoryRouter>
        <UserChip />
      </MemoryRouter>
    );
    expect(screen.getByText('Admin')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Turn off' })).not.toBeInTheDocument();
  });

  it('renders Turn on button when user can elevate', () => {
    const openElevationModal = vi.fn();
    mockUseAuth.mockReturnValue({
      session: { username: 'alice', uid: 1000, can_elevate: true },
      logout: vi.fn(),
      isElevated: false,
      dropElevation: vi.fn(),
      openElevationModal,
    });
    render(
      <MemoryRouter>
        <UserChip />
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole('button', { name: 'Turn on' }));
    expect(openElevationModal).toHaveBeenCalledTimes(1);
  });

  it('renders no elevation controls when user cannot elevate', () => {
    mockUseAuth.mockReturnValue({
      session: { username: 'guest', uid: 1001, can_elevate: false },
      logout: vi.fn(),
      isElevated: false,
      dropElevation: vi.fn(),
      openElevationModal: vi.fn(),
    });
    render(
      <MemoryRouter>
        <UserChip />
      </MemoryRouter>
    );
    expect(screen.queryByText('Admin')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Turn on' })).not.toBeInTheDocument();
  });
});
