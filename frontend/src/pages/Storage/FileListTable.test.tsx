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
  it('supports keyboard activation on list rows and sort buttons', () => {
    const onNavigate = vi.fn();
    const onPreview = vi.fn();
    const onSort = vi.fn();
    const onRename = vi.fn();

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
        onRename={onRename}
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
    expect(docsRow).toHaveAttribute('role', 'button');
    expect(docsRow).toHaveAttribute('tabindex', '0');

    fireEvent.keyDown(docsRow, { key: 'Enter' });
    expect(onNavigate).toHaveBeenCalledWith('/home/user/docs');

    const fileRow = screen.getByText('readme.txt').closest('tr') as HTMLElement;
    fireEvent.keyDown(fileRow, { key: ' ' });
    expect(onPreview).toHaveBeenCalledWith('/home/user/readme.txt');

    // Action button keydown inside row should not trigger row preview
    const renameButtons = screen.getAllByTitle('Rename');
    fireEvent.keyDown(renameButtons[1], { key: 'Enter' });
    expect(onPreview).toHaveBeenCalledTimes(1);
  });

  it('supports keyboard activation and selection button in grid view', () => {
    const onNavigate = vi.fn();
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
        onPreview={vi.fn()}
        onRename={vi.fn()}
        onDelete={vi.fn()}
        sortBy="name"
        sortOrder="asc"
        onSort={vi.fn()}
        onRetry={vi.fn()}
      />
    );

    const card = screen.getByTitle('docs (4 KB)');
    expect(card).toHaveAttribute('role', 'button');
    expect(card).toHaveAttribute('tabindex', '0');

    fireEvent.keyDown(card, { key: 'Enter' });
    expect(onNavigate).toHaveBeenCalledWith('/home/user/docs');

    const selectBtn = screen.getByRole('button', { name: 'Select docs' });
    fireEvent.click(selectBtn);
    expect(onToggleSelect).toHaveBeenCalledTimes(1);
    expect(onNavigate).toHaveBeenCalledTimes(1);
  });
});
