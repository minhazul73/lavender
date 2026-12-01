import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor, act, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ServicesPage } from './ServicesPage';
import { api } from '../../api/client';
import { ToastProvider } from '../../context/ToastContext';

vi.mock('../../api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

describe('ServicesPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const mockServices = [
    {
      unit: 'sshd.service',
      description: 'OpenSSH server daemon',
      scope: 'system',
      load: 'loaded',
      active: 'active',
      sub: 'running',
    },
    {
      unit: 'lavender.service',
      description: 'Lavender Linux Dashboard',
      scope: 'system',
      load: 'loaded',
      active: 'active',
      sub: 'running',
    },
    {
      unit: 'user-agent.service',
      description: 'User notification agent',
      scope: 'user',
      load: 'loaded',
      active: 'inactive',
      sub: 'dead',
    },
  ];

  it('renders services list with name, scope and status', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      services: mockServices,
      count: 3,
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <ServicesPage />
        </MemoryRouter>
      </ToastProvider>
    );

    expect(await screen.findByText('sshd.service')).toBeInTheDocument();
    expect(screen.getByText('lavender.service')).toBeInTheDocument();
    expect(screen.getByText('user-agent.service')).toBeInTheDocument();
    expect(screen.getByText('OpenSSH server daemon')).toBeInTheDocument();
  });

  it('filters services based on search query', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      services: mockServices,
      count: 3,
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <ServicesPage />
        </MemoryRouter>
      </ToastProvider>
    );

    await screen.findByText('sshd.service');

    const searchInput = screen.getByPlaceholderText(/search services/i);
    fireEvent.change(searchInput, { target: { value: 'lavender' } });

    expect(screen.getByText('lavender.service')).toBeInTheDocument();
    expect(screen.queryByText('sshd.service')).toBeNull();
  });

  it('filters services based on scope filter', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      services: mockServices,
      count: 3,
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <ServicesPage />
        </MemoryRouter>
      </ToastProvider>
    );

    await screen.findByText('sshd.service');

    const scopeSelect = screen.getByDisplayValue('All Services');
    fireEvent.change(scopeSelect, { target: { value: 'user' } });

    expect(screen.getByText('user-agent.service')).toBeInTheDocument();
    expect(screen.queryByText('sshd.service')).toBeNull();
  });

  it('prompts confirm modal on restart action and posts to API', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      services: mockServices,
      count: 3,
    });
    (api.post as ReturnType<typeof vi.fn>).mockResolvedValue({
      success: true,
      action: 'restart',
      service: 'sshd.service',
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <ServicesPage />
        </MemoryRouter>
      </ToastProvider>
    );

    await screen.findByText('sshd.service');

    const restartBtns = screen.getAllByTitle('Restart Service');
    act(() => {
      fireEvent.click(restartBtns[0]);
    });

    // Modal appears
    expect(await screen.findByText('RESTART Service')).toBeInTheDocument();
    expect(screen.getByText(/Are you sure you want to restart unit 'sshd.service'/i)).toBeInTheDocument();

    const dialog = screen.getByRole('dialog');
    const confirmBtn = within(dialog).getByRole('button', { name: /restart/i });
    act(() => {
      fireEvent.click(confirmBtn);
    });

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/api/system/services/action', {
        service: 'sshd.service',
        action: 'restart',
        user: false,
      });
    });
  });

  it('opens service detail modal when clicking a service item row', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockImplementation((url: string) => {
      if (url.includes('/api/system/services/')) {
        return Promise.resolve({
          unit: 'sshd.service',
          description: 'OpenSSH server daemon',
          active: true,
          active_state: 'active',
          sub_state: 'running',
          load_state: 'loaded',
        });
      }
      return Promise.resolve({
        services: mockServices,
        count: 3,
      });
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <ServicesPage />
        </MemoryRouter>
      </ToastProvider>
    );

    const sshdRow = await screen.findByText('sshd.service');
    act(() => {
      fireEvent.click(sshdRow);
    });

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith(
        expect.stringContaining('/api/system/services/sshd.service')
      );
    });
  });

  it('handles clipboard rejection cleanly in service detail and logs modals', async () => {
    const originalClipboard = navigator.clipboard;
    const writeText = vi.fn().mockRejectedValue(new Error('Clipboard denied'));
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    (api.get as ReturnType<typeof vi.fn>).mockImplementation((url: string) => {
      if (url.includes('/api/system/logs')) {
        return Promise.resolve({ logs: 'line1\nline2' });
      }
      if (url.includes('/api/system/services/')) {
        return Promise.resolve({
          name: 'sshd.service',
          user: false,
          output: 'active output',
          active: true,
          active_state: 'active',
          sub_state: 'running',
          description: 'OpenSSH server daemon',
          unit_file_state: 'enabled',
          since: 'Mon',
          tasks: '1',
          main_pid: 100,
          process_name: 'sshd',
          memory: '4M',
          cpu: '1ms',
          docs: '',
        });
      }
      return Promise.resolve({ services: mockServices, count: 3 });
    });

    try {
      render(
        <ToastProvider>
          <MemoryRouter>
            <ServicesPage />
          </MemoryRouter>
        </ToastProvider>
      );

      const sshdRow = await screen.findByText('sshd.service');
      act(() => {
        fireEvent.click(sshdRow);
      });

      const copyNameBtn = await screen.findByTitle('Copy service name');
      await act(async () => {
        fireEvent.click(copyNameBtn);
        await Promise.resolve();
      });
      expect(writeText).toHaveBeenCalledWith('sshd.service');
      expect(copyNameBtn).not.toHaveClass('copied');

      const logsBtn = screen.getAllByRole('button', { name: 'Logs' })[0];
      act(() => {
        fireEvent.click(logsBtn);
      });

      const copyLogsBtn = await screen.findByTitle('Copy logs');
      await act(async () => {
        fireEvent.click(copyLogsBtn);
        await Promise.resolve();
      });
      expect(writeText).toHaveBeenCalledWith('line1\nline2');
      expect(within(copyLogsBtn).getByText('Copy')).toBeInTheDocument();
      expect(within(copyLogsBtn).queryByText('Copied')).not.toBeInTheDocument();
    } finally {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: originalClipboard,
      });
    }
  });

  it('shows copied indicators in service detail and logs modals only after write resolves', async () => {
    const originalClipboard = navigator.clipboard;
    let resolveNameWrite!: () => void;
    let resolveLogsWrite!: () => void;
    const writeText = vi
      .fn()
      .mockImplementationOnce(
        () =>
          new Promise<void>((resolve) => {
            resolveNameWrite = resolve;
          })
      )
      .mockImplementationOnce(
        () =>
          new Promise<void>((resolve) => {
            resolveLogsWrite = resolve;
          })
      );
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    (api.get as ReturnType<typeof vi.fn>).mockImplementation((url: string) => {
      if (url.includes('/api/system/logs')) {
        return Promise.resolve({ logs: 'line1\nline2' });
      }
      if (url.includes('/api/system/services/')) {
        return Promise.resolve({
          name: 'sshd.service',
          user: false,
          output: 'active output',
          active: true,
          active_state: 'active',
          sub_state: 'running',
          description: 'OpenSSH server daemon',
          unit_file_state: 'enabled',
          since: 'Mon',
          tasks: '1',
          main_pid: 100,
          process_name: 'sshd',
          memory: '4M',
          cpu: '1ms',
          docs: '',
        });
      }
      return Promise.resolve({ services: mockServices, count: 3 });
    });

    try {
      render(
        <ToastProvider>
          <MemoryRouter>
            <ServicesPage />
          </MemoryRouter>
        </ToastProvider>
      );

      const sshdRow = await screen.findByText('sshd.service');
      act(() => {
        fireEvent.click(sshdRow);
      });

      const copyNameBtn = await screen.findByTitle('Copy service name');
      act(() => {
        fireEvent.click(copyNameBtn);
      });
      expect(copyNameBtn).not.toHaveClass('copied');

      await act(async () => {
        resolveNameWrite();
        await Promise.resolve();
      });
      expect(copyNameBtn).toHaveClass('copied');

      const logsBtn = screen.getAllByRole('button', { name: 'Logs' })[0];
      act(() => {
        fireEvent.click(logsBtn);
      });

      const copyLogsBtn = await screen.findByTitle('Copy logs');
      act(() => {
        fireEvent.click(copyLogsBtn);
      });
      expect(within(copyLogsBtn).queryByText('Copied')).not.toBeInTheDocument();

      await act(async () => {
        resolveLogsWrite();
        await Promise.resolve();
      });
      expect(within(copyLogsBtn).getByText('Copied')).toBeInTheDocument();
    } finally {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: originalClipboard,
      });
    }
  });

  it('refreshes detail modal on service action, copies terminal output, and opens logs from detail modal', async () => {
    const originalClipboard = navigator.clipboard;
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    (api.get as ReturnType<typeof vi.fn>).mockImplementation((url: string) => {
      if (url.includes('/api/system/logs')) {
        return Promise.resolve({ logs: 'detail-log-line' });
      }
      if (url.includes('/api/system/services/')) {
        return Promise.resolve({
          name: 'sshd.service',
          user: false,
          output: 'systemd status output',
          active: true,
          active_state: 'active',
          sub_state: 'running',
          description: 'OpenSSH server daemon',
          unit_file_state: 'enabled',
          since: 'Mon',
          tasks: '1',
          main_pid: 100,
          process_name: 'sshd',
          memory: '4M',
          cpu: '1ms',
          docs: '',
        });
      }
      return Promise.resolve({ services: mockServices, count: 3 });
    });
    (api.post as ReturnType<typeof vi.fn>).mockResolvedValue({ success: true });

    try {
      render(
        <ToastProvider>
          <MemoryRouter>
            <ServicesPage />
          </MemoryRouter>
        </ToastProvider>
      );

      // Page-level refresh
      const refreshPageBtn = await screen.findByRole('button', { name: 'Refresh' });
      await act(async () => {
        fireEvent.click(refreshPageBtn);
        await Promise.resolve();
      });

      const sshdRow = await screen.findByText('sshd.service');
      act(() => {
        fireEvent.click(sshdRow);
      });

      // Copy terminal output inside ServiceDetailModal
      const copyTermBtn = await screen.findByTitle('Copy terminal output');
      await act(async () => {
        fireEvent.click(copyTermBtn);
        await Promise.resolve();
      });
      expect(writeText).toHaveBeenCalledWith('systemd status output');
      expect(within(copyTermBtn).getByText('Copied')).toBeInTheDocument();

      // Open logs from ServiceDetailModal footer
      const viewLogsBtn = screen.getByRole('button', { name: /View Logs/i });
      act(() => {
        fireEvent.click(viewLogsBtn);
      });
      expect(await screen.findByText(/Logs: sshd\.service/i)).toBeInTheDocument();

      // Refresh inside ServiceLogsModal
      const logsDialog = screen.getByText(/Logs: sshd\.service/i).closest('.service-logs-modal') as HTMLElement;
      await act(async () => {
        fireEvent.click(within(logsDialog).getByRole('button', { name: 'Refresh' }));
        await Promise.resolve();
      });
      fireEvent.click(within(logsDialog).getByTitle('Close'));

      // Execute Restart from ServiceDetailModal while viewingService is open
      const detailDialog = screen.getByText('systemd status output').closest('.service-modal-wrap') as HTMLElement;
      fireEvent.click(within(detailDialog).getByRole('button', { name: 'Restart' }));
      const confirmDialog = await screen.findByRole('dialog');
      await act(async () => {
        fireEvent.click(within(confirmDialog).getByRole('button', { name: /Restart Service/i }));
        await Promise.resolve();
      });

      await waitFor(() => {
        expect(api.post).toHaveBeenCalledWith('/api/system/services/action', {
          service: 'sshd.service',
          action: 'restart',
          user: false,
        });
      });
    } finally {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: originalClipboard,
      });
    }
  });
});
