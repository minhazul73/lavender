import React from 'react';
import { CheckSquare, Square } from 'lucide-react';
import type { FileItem, FileSortColumn, FileSortOrder } from '../../api/types/storage';
import { FileListRow } from './FileListRow';

export interface FileListViewProps {
  items: FileItem[];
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
}

export const FileListView: React.FC<FileListViewProps> = ({
  items,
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
}) => {
  const getAriaSort = (col: FileSortColumn): 'ascending' | 'descending' | 'none' => {
    if (sortBy !== col) return 'none';
    return sortOrder === 'asc' ? 'ascending' : 'descending';
  };

  const getSortIndicator = (col: FileSortColumn): string => {
    if (sortBy !== col) return '';
    return sortOrder === 'asc' ? '▲' : '▼';
  };

  const renderSortableTh = (
    col: FileSortColumn,
    label: string,
    className: string,
    width?: string
  ) => (
    <th className={className} style={width ? { width } : undefined} aria-sort={getAriaSort(col)}>
      <button type="button" className="file-sort-btn" onClick={() => onSort(col)}>
        {label} {getSortIndicator(col)}
      </button>
    </th>
  );

  const allSelected = selectedPaths.size === items.length && items.length > 0;

  return (
    <table className="file-table">
      <thead>
        <tr>
          <th className="file-col-select" style={{ width: '36px', textAlign: 'center' }}>
            <button
              type="button"
              className="btn btn-xs btn-ghost"
              onClick={onToggleSelectAll}
              style={{ padding: '2px' }}
              title="Select All"
              aria-label="Select All"
            >
              {allSelected ? (
                <CheckSquare size={15} color="var(--purple)" />
              ) : (
                <Square size={15} />
              )}
            </button>
          </th>
          {renderSortableTh('name', 'Name', 'file-col-name')}
          {renderSortableTh('size', 'Size', 'file-col-size', '100px')}
          <th className="file-col-perms" style={{ width: '120px' }}>Permissions</th>
          <th className="file-col-owner" style={{ width: '120px' }}>Owner</th>
          {renderSortableTh('modified', 'Modified', 'file-col-modified', '150px')}
          <th className="file-col-actions" style={{ width: '110px', textAlign: 'right' }}>Actions</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <FileListRow
            key={item.path}
            item={item}
            isSelected={selectedPaths.has(item.path)}
            onToggleSelect={onToggleSelect}
            onNavigate={onNavigate}
            onPreview={onPreview}
            onRename={onRename}
            onDelete={onDelete}
          />
        ))}
      </tbody>
    </table>
  );
};
