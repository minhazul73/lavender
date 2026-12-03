import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { FilePreviewModal } from './FilePreviewModal';
import { api } from '../../api/client';
import { ToastProvider } from '../../context/ToastContext';

vi.mock('../../api/client', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

describe('FilePreviewModal', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const textFileResponse = {
    name: 'notes.txt',
    path: '/home/user/notes.txt',
    is_text: true,
    is_writable: true,
    category: 'text',
    content: 'hello world',
    size_human: '11 B',
    permissions: 'rw-r--r--',
    line_count: 1,
  };

  it('saves via button click and handles save errors with Ctrl+S cleanly', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue(textFileResponse);
    (api.post as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce({ success: true })
      .mockRejectedValueOnce(new Error('Disk full'));

    render(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/home/user/notes.txt" onClose={vi.fn()} />
      </ToastProvider>
    );

    const editBtn = await screen.findByRole('button', { name: /Edit/i });
    act(() => {
      fireEvent.click(editBtn);
    });

    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'updated text' } });

    const saveBtn = screen.getByRole('button', { name: /Save/i });
    await act(async () => {
      fireEvent.click(saveBtn);
    });

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith('/api/storage/file/save', {
        path: '/home/user/notes.txt',
        content: 'updated text',
      });
    });

    // Re-enter edit mode and trigger Ctrl+S when save rejects
    const editAgainBtn = await screen.findByRole('button', { name: /Edit/i });
    act(() => {
      fireEvent.click(editAgainBtn);
    });

    const editor = screen.getByRole('textbox');
    await act(async () => {
      fireEvent.keyDown(editor, { key: 's', ctrlKey: true });
    });

    expect(await screen.findByText('Disk full')).toBeInTheDocument();
  });

  it('renders truncated text banner, toggles wrap, and cancels edits', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockResolvedValue({
      ...textFileResponse,
      truncated: true,
    });

    render(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/home/user/notes.txt" onClose={vi.fn()} />
      </ToastProvider>
    );

    expect(
      await screen.findByText(/Large file preview is truncated to 2 MB/i)
    ).toBeInTheDocument();

    const wrapBtn = screen.getByTitle('Toggle Word Wrap');
    expect(wrapBtn).toHaveTextContent('Unwrap');
    fireEvent.click(wrapBtn);
    expect(wrapBtn).toHaveTextContent('Wrap');

    fireEvent.click(screen.getByRole('button', { name: /Edit/i }));
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'discard me' } });
    fireEvent.click(screen.getByRole('button', { name: /Cancel/i }));

    expect(screen.getByText('hello world')).toBeInTheDocument();
  });

  it('renders image, video, audio, and binary previews appropriately', async () => {
    (api.get as ReturnType<typeof vi.fn>)
      .mockResolvedValueOnce({
        name: 'photo.png',
        path: '/tmp/photo.png',
        is_text: false,
        category: 'image',
        size_human: '10 KB',
        permissions: 'rw-r--r--',
      })
      .mockResolvedValueOnce({
        name: 'clip.mp4',
        path: '/tmp/clip.mp4',
        is_text: false,
        category: 'video',
        size_human: '12 MB',
        permissions: 'rw-r--r--',
      })
      .mockResolvedValueOnce({
        name: 'track.mp3',
        path: '/tmp/track.mp3',
        is_text: false,
        category: 'audio',
        size_human: '3 MB',
        permissions: 'rw-r--r--',
      })
      .mockResolvedValueOnce({
        name: 'archive.bin',
        path: '/tmp/archive.bin',
        is_text: false,
        category: 'binary',
        size_human: '4 MB',
        permissions: 'rw-r--r--',
      });

    const { container, rerender } = render(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/tmp/photo.png" onClose={vi.fn()} />
      </ToastProvider>
    );

    const img = await screen.findByAltText('photo.png');
    expect(img).toHaveAttribute('src', '/api/storage/file/raw?path=%2Ftmp%2Fphoto.png');

    rerender(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/tmp/clip.mp4" onClose={vi.fn()} />
      </ToastProvider>
    );
    await waitFor(() => {
      expect(container.querySelector('video')).toHaveAttribute(
        'src',
        '/api/storage/file/raw?path=%2Ftmp%2Fclip.mp4'
      );
    });

    rerender(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/tmp/track.mp3" onClose={vi.fn()} />
      </ToastProvider>
    );
    await waitFor(() => {
      expect(container.querySelector('audio')).toHaveAttribute(
        'src',
        '/api/storage/file/raw?path=%2Ftmp%2Ftrack.mp3'
      );
    });

    rerender(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/tmp/archive.bin" onClose={vi.fn()} />
      </ToastProvider>
    );

    expect(await screen.findByText(/Binary or non-text file \(4 MB\)/i)).toBeInTheDocument();
  });

  it('renders error view when file fetch fails', async () => {
    (api.get as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('Permission denied'));

    render(
      <ToastProvider>
        <FilePreviewModal isOpen={true} filePath="/root/secret" onClose={vi.fn()} />
      </ToastProvider>
    );

    expect(await screen.findByText('Permission denied')).toBeInTheDocument();
  });
});
