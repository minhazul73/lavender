import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { FileListTable } from './FileListTable';
import type { FileItem } from '../../api/types/storage';

const sampleItems: FileItem[] = [
  {
    name: 'docs',
    path: '/home/user/docs',
    is_dir: true,
    is_symlink: false,
    size: 4096,
    size_human: '4 KB',
    modified: 1700000000,
    modified_human: 'Nov 14',
    permissions: 'drwxr-xr-x',
    owner: 'user',
    group: 'user',
    category: 'folder',
    extension: '',
    mime_type: 'inode/directory',
    is_writable: true,
  },
  {
    name: 'readme.txt',
    path: '/home/user/readme.txt',
    is_dir: false,
    is_symlink: false,
    size: 120,
    size_human: '120 B',
    modified: 1700000100,
    modified_human: 'Nov 14',
    permissions: '-rw-r--r--',
    owner: 'user',
    group: 'user',
    category: 'text',
    extension: '.txt',
    mime_type: 'text/plain',
    is_writable: true,
  },
];

describe('FileListTable keyboard and semantic accessibility', () => {
  it('preserves native row semantics and puts keyboard activation in the Name cell', () => {
    const onNavigate = vi.fn();
    const onPreview = vi.fn();
    const onSort = vi.fn();

    render(
      <FileListTable
        loading={false}
        error={null}
        items={sampleItems}
        searchQuery=""
        viewMode="list"
        selectedPaths={new Set()}
        onToggleSelectAll={vi.fn()}
        onToggleSelect={vi.fn()}
        onNavigate={onNavigate}
        onPreview={onPreview}
        onRename={vi.fn()}
        onDelete={vi.fn()}
        sortBy="name"
        sortOrder="asc"
        onSort={onSort}
        onRetry={vi.fn()}
      />
    );

    const nameSortBtn = screen.getByRole('button', { name: /^Name/i });
    fireEvent.click(nameSortBtn);
    expect(onSort).toHaveBeenCalledWith('name');

    const docsRow = screen.getByText('docs').closest('tr') as HTMLElement;
    expect(docsRow).not.toHaveAttribute('role', 'button');
    expect(docsRow).not.toHaveAttribute('tabindex');

    const docsTrigger = screen.getByTitle('docs');
    expect(docsTrigger.tagName).toBe('BUTTON');
    expect(docsTrigger).toHaveAttribute('type', 'button');
    fireEvent.click(docsTrigger);
    expect(onNavigate).toHaveBeenCalledWith('/home/user/docs');

    const fileTrigger = screen.getByTitle('readme.txt');
    expect(fileTrigger.tagName).toBe('BUTTON');
    expect(fileTrigger).toHaveAttribute('type', 'button');
    fireEvent.click(fileTrigger);
    expect(onPreview).toHaveBeenCalledWith('/home/user/readme.txt');

    // Action button click does not trigger file preview
    const renameButtons = screen.getAllByTitle('Rename');
    fireEvent.click(renameButtons[1]);
    expect(onPreview).toHaveBeenCalledTimes(1);
  });

  it('supports list row selection, enter-folder, delete buttons, and all category icons', () => {
    const onToggleSelect = vi.fn();
    const onNavigate = vi.fn();
    const onDelete = vi.fn();

    const categoryItems: FileItem[] = [
      ...sampleItems,
      ...(['code', 'image', 'video', 'audio', 'archive', 'document', 'binary'] as const).map(
        (category, idx) => ({
          name: `file-${category}`,
          path: `/home/user/file-${category}`,
          is_dir: false,
          is_symlink: false,
          size: 100 + idx,
          size_human: '100 B',
          modified: 1700000200,
          modified_human: 'Nov 14',
          permissions: '-rw-r--r--',
          owner: 'user',
          group: 'user',
          category,
          extension: '',
          mime_type: 'application/octet-stream',
          is_writable: true,
        })
      ),
    ];

    render(
      <FileListTable
        loading={false}
        error={null}
        items={categoryItems}
        searchQuery=""
        viewMode="list"
        selectedPaths={new Set()}
        onToggleSelectAll={vi.fn()}
        onToggleSelect={onToggleSelect}
        onNavigate={onNavigate}
        onPreview={vi.fn()}
        onRename={vi.fn()}
        onDelete={onDelete}
        sortBy="size"
        sortOrder="desc"
        onSort={vi.fn()}
        onRetry={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: 'Select docs' }));
    expect(onToggleSelect).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTitle('Enter folder'));
    expect(onNavigate).toHaveBeenCalledWith('/home/user/docs');

    const deleteButtons = screen.getAllByTitle('Delete');
    fireEvent.click(deleteButtons[0]);
    expect(onDelete).toHaveBeenCalledWith(['/home/user/docs']);

    expect(screen.getByText('file-code')).toBeInTheDocument();
    expect(screen.getByText('file-binary')).toBeInTheDocument();
  });

  it('keeps grid card container noninteractive with sibling open and selection buttons', () => {
    const onNavigate = vi.fn();
    const onPreview = vi.fn();
    const onToggleSelect = vi.fn();

    render(
      <FileListTable
        loading={false}
        error={null}
        items={sampleItems}
        searchQuery=""
        viewMode="grid"
        selectedPaths={new Set()}
        onToggleSelectAll={vi.fn()}
        onToggleSelect={onToggleSelect}
        onNavigate={onNavigate}
        onPreview={onPreview}
        onRename={vi.fn()}
        onDelete={vi.fn()}
        sortBy="name"
        sortOrder="asc"
        onSort={vi.fn()}
        onRetry={vi.fn()}
      />
    );

    const openBtn = screen.getByTitle('docs (4 KB)');
    expect(openBtn.tagName).toBe('BUTTON');
    expect(openBtn).toHaveAttribute('type', 'button');

    const card = openBtn.closest('.file-grid-card') as HTMLElement;
    expect(card).not.toHaveAttribute('role', 'button');
    expect(card).not.toHaveAttribute('tabindex');

    const selectBtn = screen.getByRole('button', { name: 'Select docs' });
    expect(openBtn.contains(selectBtn)).toBe(false);
    expect(selectBtn.contains(openBtn)).toBe(false);

    fireEvent.click(openBtn);
    expect(onNavigate).toHaveBeenCalledWith('/home/user/docs');

    fireEvent.click(selectBtn);
    expect(onToggleSelect).toHaveBeenCalledTimes(1);
    expect(onNavigate).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTitle('readme.txt (120 B)'));
    expect(onPreview).toHaveBeenCalledWith('/home/user/readme.txt');
  });

  it('renders loading, error retry, and empty directory states cleanly', () => {
    const onRetry = vi.fn();
    const baseProps = {
      items: [],
      searchQuery: '',
      viewMode: 'list' as const,
      selectedPaths: new Set<string>(),
      onToggleSelectAll: vi.fn(),
      onToggleSelect: vi.fn(),
      onNavigate: vi.fn(),
      onPreview: vi.fn(),
      onRename: vi.fn(),
      onDelete: vi.fn(),
      sortBy: 'name' as const,
      sortOrder: 'asc' as const,
      onSort: vi.fn(),
      onRetry,
    };

    const { rerender } = render(<FileListTable {...baseProps} loading={true} error={null} />);
    expect(screen.getByText(/Loading folder contents/i)).toBeInTheDocument();

    rerender(<FileListTable {...baseProps} loading={false} error="Failed to read directory" />);
    expect(screen.getByText('Failed to read directory')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    rerender(<FileListTable {...baseProps} loading={false} error={null} searchQuery="missing" />);
    expect(screen.getByText('No files matching "missing"')).toBeInTheDocument();

    rerender(<FileListTable {...baseProps} loading={false} error={null} searchQuery="" />);
    expect(screen.getByText('This directory is empty.')).toBeInTheDocument();
  });
});
