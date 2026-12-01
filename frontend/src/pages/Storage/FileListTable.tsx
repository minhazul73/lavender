import React from 'react';
import type { FileItem, FileSortColumn, FileSortOrder } from '../../api/types/storage';
import { FileListView } from './FileListView';
import { FileGridView } from './FileGridView';

export interface FileListTableProps {
  loading: boolean;
  error: string | null;
  items: FileItem[];
  searchQuery: string;
  viewMode: 'list' | 'grid';
  selectedPaths: Set<string>;
  onToggleSelectAll: () => void;
  onToggleSelect: (path: string, e: React.MouseEvent) => void;
  onNavigate: (path: string) => void;
  onPreview: (path: string) => void;
  onRename: (item: FileItem) => void;
  onDelete: (paths: string[]) => void;
  sortBy: FileSortColumn;
  sortOrder: FileSortOrder;
  onSort: (column: FileSortColumn) => void;
  onRetry: () => void;
}

export const FileListTable: React.FC<FileListTableProps> = ({
  loading,
  error,
  items,
  searchQuery,
  viewMode,
  selectedPaths,
  onToggleSelectAll,
  onToggleSelect,
  onNavigate,
  onPreview,
  onRename,
  onDelete,
  sortBy,
  sortOrder,
  onSort,
  onRetry,
}) => {
  return (
    <div className="file-content-scroll">
      {loading ? (
        <div style={{ padding: '60px', textAlign: 'center', color: 'var(--text-muted)' }}>
          Loading folder contents…
        </div>
      ) : error ? (
        <div style={{ padding: '40px', textAlign: 'center', color: '#f87171' }}>
          <p style={{ margin: '0 0 12px', fontWeight: 600 }}>{error}</p>
          <button type="button" className="btn btn-xs btn-secondary" onClick={onRetry}>
            Retry
          </button>
        </div>
      ) : items.length === 0 ? (
        <div style={{ padding: '60px', textAlign: 'center', color: 'var(--text-muted)' }}>
          {searchQuery ? `No files matching "${searchQuery}"` : 'This directory is empty.'}
        </div>
      ) : viewMode === 'list' ? (
        <FileListView
          items={items}
          selectedPaths={selectedPaths}
          onToggleSelectAll={onToggleSelectAll}
          onToggleSelect={onToggleSelect}
          onNavigate={onNavigate}
          onPreview={onPreview}
          onRename={onRename}
          onDelete={onDelete}
          sortBy={sortBy}
          sortOrder={sortOrder}
          onSort={onSort}
        />
      ) : (
        <FileGridView
          items={items}
          selectedPaths={selectedPaths}
          onToggleSelect={onToggleSelect}
          onNavigate={onNavigate}
          onPreview={onPreview}
        />
      )}
    </div>
  );
};
