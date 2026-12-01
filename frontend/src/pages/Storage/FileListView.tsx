import React from 'react';
import { CheckSquare, Square, Folder, Download, Edit3, Trash2 } from 'lucide-react';
import type { FileItem } from '../../api/types/storage';
import { getFileCategoryIcon } from './fileCategoryIcon';

export interface FileListViewProps {
  items: FileItem[];
  selectedPaths: Set<string>;
  onToggleSelectAll: () => void;
  onToggleSelect: (path: string, e: React.MouseEvent) => void;
  onNavigate: (path: string) => void;
  onPreview: (path: string) => void;
  onRename: (item: FileItem) => void;
  onDelete: (paths: string[]) => void;
  sortBy: 'name' | 'size' | 'modified';
  sortOrder: 'asc' | 'desc';
  onSort: (column: 'name' | 'size' | 'modified') => void;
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
  const getAriaSort = (col: 'name' | 'size' | 'modified'): 'ascending' | 'descending' | 'none' => {
    if (sortBy !== col) return 'none';
    return sortOrder === 'asc' ? 'ascending' : 'descending';
  };

  const getSortIndicator = (col: 'name' | 'size' | 'modified'): string => {
    if (sortBy !== col) return '';
    return sortOrder === 'asc' ? '▲' : '▼';
  };

  const renderSortableTh = (
    col: 'name' | 'size' | 'modified',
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
              {selectedPaths.size === items.length && items.length > 0 ? (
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
        {items.map((item) => {
          const isSelected = selectedPaths.has(item.path);
          const handleActivateRow = () => {
            if (item.is_dir) onNavigate(item.path);
            else onPreview(item.path);
          };

          return (
            <tr key={item.path} className={`file-table-row ${isSelected ? 'selected' : ''}`}>
              <td className="file-col-select" style={{ textAlign: 'center' }}>
                <button
                  type="button"
                  className="btn btn-xs btn-ghost"
                  aria-label={`Select ${item.name}`}
                  onClick={(e) => onToggleSelect(item.path, e)}
                  style={{ padding: '2px' }}
                >
                  {isSelected ? (
                    <CheckSquare size={15} color="var(--purple)" />
                  ) : (
                    <Square size={15} color="var(--text-muted)" />
                  )}
                </button>
              </td>
              <td className="file-col-name">
                <button
                  type="button"
                  className="file-name-cell file-name-trigger"
                  title={item.name}
                  onClick={handleActivateRow}
                >
                  <div className={`file-icon-box cat-${item.category}`}>
                    {getFileCategoryIcon(item.category, item.is_dir)}
                  </div>
                  <div className="file-name-info">
                    <div className="file-name-primary">
                      <span className="file-name-text" style={{ fontWeight: item.is_dir ? 600 : 400 }}>
                        {item.name}
                      </span>
                      {item.is_symlink && (
                        <span
                          className="badge badge-lavender file-symlink-badge"
                          style={{ fontSize: '0.68rem', padding: '1px 4px' }}
                        >
                          symlink
                        </span>
                      )}
                    </div>
                    <div className="file-mobile-meta">
                      <span>{item.size_human}</span>
                      <span className="file-mobile-meta-dot">•</span>
                      <span>{item.modified_human}</span>
                    </div>
                  </div>
                </button>
              </td>
              <td className="file-col-size font-mono" style={{ color: 'var(--text-secondary)' }}>
                {item.size_human}
              </td>
              <td className="file-col-perms font-mono" style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                {item.permissions}
              </td>
              <td className="file-col-owner" style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                {item.owner}:{item.group}
              </td>
              <td className="file-col-modified" style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                {item.modified_human}
              </td>
              <td className="file-col-actions" style={{ textAlign: 'right' }}>
                <div style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                  {item.is_dir ? (
                    <button
                      type="button"
                      className="btn btn-xs btn-ghost file-row-action-btn"
                      title="Enter folder"
                      onClick={() => onNavigate(item.path)}
                      style={{ padding: '4px', color: 'var(--purple)' }}
                    >
                      <Folder size={13} />
                    </button>
                  ) : (
                    <a
                      href={`/api/storage/file/raw?path=${encodeURIComponent(item.path)}&download=true`}
                      download
                      className="btn btn-xs btn-ghost file-row-action-btn"
                      title="Download"
                      style={{ padding: '4px' }}
                    >
                      <Download size={13} />
                    </a>
                  )}
                  <button
                    type="button"
                    className="btn btn-xs btn-ghost file-row-action-btn"
                    title="Rename"
                    onClick={() => onRename(item)}
                    style={{ padding: '4px' }}
                  >
                    <Edit3 size={13} />
                  </button>
                  <button
                    type="button"
                    className="btn btn-xs btn-ghost file-row-action-btn"
                    title="Delete"
                    onClick={() => onDelete([item.path])}
                    style={{ padding: '4px', color: '#f87171' }}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
};
