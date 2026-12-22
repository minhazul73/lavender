import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor, act, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { StoragePage } from './StoragePage';
import { api } from '../../api/client';
import { ToastProvider } from '../../context/ToastContext';

vi.mock('../../api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

describe('StoragePage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const mockStorageData = {
    disks: [
      {
        mount_point: '/',
        filesystem: '/dev/mmcblk0p2',
        size: '29.1G',
        used: '4.2G',
        available: '23.4G',
        use_percent: '16%',
      },
      {
        mount_point: '/mnt/usb-drive',
        filesystem: '/dev/sda1',
        size: '118G',
        used: '45G',
        available: '67G',
        use_percent: '40%',
      },
    ],
  };

  it('renders mounted partition cards and summary table', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue(mockStorageData);

    render(
      <ToastProvider>
        <MemoryRouter>
          <StoragePage />
        </MemoryRouter>
      </ToastProvider>
    );

    expect((await screen.findAllByText('/mnt/usb-drive')).length).toBeGreaterThan(0);
    expect(screen.getAllByText('/dev/mmcblk0p2').length).toBeGreaterThan(0);
    expect(screen.getAllByText('/dev/sda1').length).toBeGreaterThan(0);
    expect(screen.getAllByText('29.1G').length).toBeGreaterThan(0);
    expect(screen.getAllByText('118G').length).toBeGreaterThan(0);
  });

  it('allows unmounting non-root drive via confirmation modal', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue(mockStorageData);
    (api.post as ReturnType<typeof vi.fn>).mockResolvedValue({
      success: true,
      message: 'Unmounted successfully',
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <StoragePage />
        </MemoryRouter>
      </ToastProvider>
    );

    await screen.findAllByText('/mnt/usb-drive');

    const unmountBtn = screen.getByRole('button', { name: /unmount/i });
    act(() => {
      fireEvent.click(unmountBtn);
    });

    // Confirmation modal appears
    expect(await screen.findByText(/Unmount Filesystem/i)).toBeInTheDocument();
    expect(screen.getByText(/Are you sure you want to unmount '\/mnt\/usb-drive'/i)).toBeInTheDocument();

    const dialog = screen.getByRole('dialog');
    const confirmBtn = within(dialog).getByRole('button', { name: /Unmount Partition/i });

    act(() => {
      fireEvent.click(confirmBtn);
    });

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        expect.stringContaining('/api/storage/unmount?mount_point=%2Fmnt%2Fusb-drive')
      );
    });
  });

  it('correctly handles legacy backend storage responses without error', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      disks: [
        {
          mount: '/media/sdcard',
          fs: '/dev/mmcblk1p1',
          size: '64G',
          used: '10G',
          avail: '54G',
          use_pct: '16%',
          pct_num: 16,
        },
      ],
    });

    render(
      <ToastProvider>
        <MemoryRouter>
          <StoragePage />
        </MemoryRouter>
      </ToastProvider>
    );

    expect((await screen.findAllByText('/media/sdcard')).length).toBeGreaterThan(0);
    expect(screen.getAllByText('/dev/mmcblk1p1').length).toBeGreaterThan(0);
    expect(screen.getAllByText('16%').length).toBeGreaterThan(0);
  });

  it('shows empty state on disks tab when no storage devices are returned', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({ disks: [] });

    render(
      <ToastProvider>
        <MemoryRouter>
          <StoragePage />
        </MemoryRouter>
      </ToastProvider>
    );

    const disksTab = await screen.findByRole('button', { name: /Partitions & Disks/i });
    act(() => {
      fireEvent.click(disksTab);
    });

    expect(await screen.findByText('No storage devices detected.')).toBeInTheDocument();
  });

  it('renders disks tab loading state and partition cards without numeric pct_num', async () => {
    let resolveGet!: (v: unknown) => void;
    (api.get as ReturnType<typeof vi.fn>).mockImplementation(
      () =>
        new Promise((res) => {
          resolveGet = res;
        })
    );

    render(
      <ToastProvider>
        <MemoryRouter>
          <StoragePage />
        </MemoryRouter>
      </ToastProvider>
    );

    fireEvent.click(screen.getByRole('button', { name: /Partitions & Disks/i }));
    expect(screen.getByText('Inspecting mounted filesystems…')).toBeInTheDocument();

    await act(async () => {
      resolveGet({
        disks: [
          { mount_point: '/data', filesystem: '/dev/sdb1', size: '50G', used: '10G', available: '40G', use_percent: '20%' },
          { mount_point: '/var', filesystem: '/dev/sdc1', size: '50G', used: '0G', available: '50G' },
        ],
      });
    });

    expect((await screen.findAllByText('/data')).length).toBeGreaterThan(0);
    expect(screen.getAllByText('20%').length).toBeGreaterThan(0);
    expect(screen.getAllByText('0%').length).toBeGreaterThan(0);
  });
});
