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
});
