import React from 'react';
import {
  Check,
  Copy,
  Download,
  Edit3,
  FileAudio,
  FileCode,
  FileImage,
  FileText,
  FileVideo,
  Save,
  X,
} from 'lucide-react';
import type { FilePreviewResponse } from '../../api/types/storage';

export interface FilePreviewHeaderProps {
  filePath: string;
  data: FilePreviewResponse | null;
  canEdit: boolean;
  isEditing: boolean;
  saving: boolean;
  copied: boolean;
  wrapLines: boolean;
  downloadUrl: string;
  onToggleWrap: () => void;
  onCopy: () => void;
  onStartEdit: () => void;
  onSave: () => void;
  onCancelEdit: () => void;
  onClose: () => void;
}

function getPreviewIcon(category: string): React.ReactNode {
  switch (category) {
    case 'code':
      return <FileCode size={20} color="#34d399" />;
    case 'image':
      return <FileImage size={20} color="#f472b6" />;
    case 'video':
      return <FileVideo size={20} color="#c084fc" />;
    case 'audio':
      return <FileAudio size={20} color="#fbbf24" />;
    default:
      return <FileText size={20} color="#a78bfa" />;
  }
}

export const FilePreviewHeader: React.FC<FilePreviewHeaderProps> = ({
  filePath,
  data,
  canEdit,
  isEditing,
  saving,
  copied,
  wrapLines,
  downloadUrl,
  onToggleWrap,
  onCopy,
  onStartEdit,
  onSave,
  onCancelEdit,
  onClose,
}) => {
  const category = data?.category || 'text';
  const displayName = data?.name || filePath.split('/').pop();

  return (
    <div className="preview-modal-header">
      <div
        className="preview-modal-title-group"
        style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}
      >
        {getPreviewIcon(category)}
        <div style={{ minWidth: 0 }}>
          <h3
            style={{
              margin: 0,
              fontSize: '1rem',
              fontWeight: 600,
              color: 'var(--text-primary)',
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              maxWidth: '420px',
            }}
            title={data?.name || filePath}
          >
            {displayName}
          </h3>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            {data?.size_human || '—'} · {data?.permissions || ''} · {filePath}
          </div>
        </div>
      </div>

      <div
        className="preview-modal-actions"
        style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
      >
        {data?.is_text && (
          <>
            <button
              type="button"
              className="btn btn-xs btn-secondary"
              onClick={onToggleWrap}
              title="Toggle Word Wrap"
            >
              {wrapLines ? 'Unwrap' : 'Wrap'}
            </button>

            <button
              type="button"
              className="btn btn-xs btn-secondary"
              onClick={onCopy}
              title="Copy file content"
            >
              {copied ? <Check size={14} color="var(--green)" /> : <Copy size={14} />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>

            {canEdit && (
              <button
                type="button"
                className={`btn btn-xs ${isEditing ? 'btn-primary' : 'btn-secondary'}`}
                onClick={isEditing ? onSave : onStartEdit}
                disabled={saving}
              >
                {isEditing ? (
                  <>
                    <Save size={14} />
                    <span>{saving ? 'Saving…' : 'Save'}</span>
                  </>
                ) : (
                  <>
                    <Edit3 size={14} />
                    <span>Edit</span>
                  </>
                )}
              </button>
            )}

            {isEditing && (
              <button type="button" className="btn btn-xs btn-ghost" onClick={onCancelEdit} disabled={saving}>
                Cancel
              </button>
            )}
          </>
        )}

        <a
          href={downloadUrl}
          download
          className="btn btn-xs btn-secondary"
          style={{ textDecoration: 'none' }}
          title="Download file"
        >
          <Download size={14} />
          <span>Download</span>
        </a>

        <button
          type="button"
          className="btn btn-xs btn-ghost"
          onClick={onClose}
          title="Close modal"
          aria-label="Close modal"
          style={{ padding: '6px' }}
        >
          <X size={18} />
        </button>
      </div>
    </div>
  );
};
