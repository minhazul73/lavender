import React from 'react';
import { CheckSquare, Square, Folder } from 'lucide-react';
import type { FileItem } from '../../api/types/storage';
import { getFileCategoryIcon } from './fileCategoryIcon';

export interface FileGridViewProps {
  items: FileItem[];
  selectedPaths: Set<string>;
  onToggleSelect: (path: string, e: React.MouseEvent) => void;
  onNavigate: (path: string) => void;
  onPreview: (path: string) => void;
}

export const FileGridView: React.FC<FileGridViewProps> = ({
  items,
  selectedPaths,
  onToggleSelect,
  onNavigate,
  onPreview,
}) => {
  return (
    <div className="file-grid-container">
      {items.map((item) => {
        const isSelected = selectedPaths.has(item.path);
        const handleActivateCard = () => {
          if (item.is_dir) onNavigate(item.path);
          else onPreview(item.path);
        };

        return (
          <div key={item.path} className={`file-grid-card ${isSelected ? 'selected' : ''}`}>
            <button
              type="button"
              className="btn btn-xs btn-ghost file-grid-select-btn"
              aria-label={`Select ${item.name}`}
              onClick={(e) => onToggleSelect(item.path, e)}
            >
              {isSelected ? (
                <CheckSquare size={15} color="var(--purple)" />
              ) : (
                <Square size={15} color="var(--text-dim)" />
              )}
            </button>
            <button
              type="button"
              className="file-grid-open-btn"
              onClick={handleActivateCard}
              title={`${item.name} (${item.size_human})`}
            >
              <div className={`file-grid-icon-box cat-${item.category}`}>
                {item.is_dir ? <Folder size={32} color="#c4b5fd" /> : getFileCategoryIcon(item.category, false)}
              </div>
              <div className="file-grid-name">{item.name}</div>
              <div className="file-grid-meta">{item.size_human}</div>
            </button>
          </div>
        );
      })}
    </div>
  );
};
