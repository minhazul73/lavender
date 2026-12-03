import React, { useEffect } from 'react';
import { ShieldAlert } from 'lucide-react';
import type { FilePreviewResponse } from '../../api/types/storage';

export interface TextFilePreviewProps {
  data: FilePreviewResponse;
  isEditing: boolean;
  editContent: string;
  wrapLines: boolean;
  showElevatedBadge: boolean;
  textareaRef: React.RefObject<HTMLTextAreaElement>;
  onChangeContent: (value: string) => void;
  onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
}

export const TextFilePreview: React.FC<TextFilePreviewProps> = ({
  data,
  isEditing,
  editContent,
  wrapLines,
  showElevatedBadge,
  textareaRef,
  onChangeContent,
  onKeyDown,
}) => {
  useEffect(() => {
    if (isEditing) {
      textareaRef.current?.focus();
    }
  }, [isEditing, textareaRef]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: '8px' }}>
      {data.truncated && (
        <div
          style={{
            padding: '8px 12px',
            borderRadius: 'var(--radius-sm)',
            background: 'rgba(245, 158, 11, 0.15)',
            border: '1px solid rgba(245, 158, 11, 0.3)',
            color: '#fbbf24',
            fontSize: '0.8rem',
          }}
        >
          Large file preview is truncated to 2 MB. Download file to view full contents.
        </div>
      )}

      {isEditing ? (
        <>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: '0.74rem',
              color: 'var(--text-muted)',
              padding: '0 2px',
            }}
          >
            <span>
              Shortcuts: <strong>Ctrl+S</strong> to save · <strong>Tab</strong> to indent
            </span>
            {showElevatedBadge && (
              <span
                className="badge badge-lavender"
                style={{
                  fontSize: '0.68rem',
                  padding: '1px 6px',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <ShieldAlert size={11} />
                Elevated / Sudo Edit
              </span>
            )}
          </div>
          <textarea
            ref={textareaRef}
            className="code-editor-area"
            value={editContent}
            onChange={(e) => onChangeContent(e.target.value)}
            onKeyDown={onKeyDown}
            style={{
              flex: 1,
              minHeight: '420px',
              whiteSpace: wrapLines ? 'pre-wrap' : 'pre',
            }}
            placeholder="File content..."
            spellCheck={false}
          />
        </>
      ) : (
        <pre
          style={{
            margin: 0,
            padding: '16px',
            borderRadius: 'var(--radius-md)',
            background: 'rgba(5, 12, 24, 0.85)',
            border: '1px solid var(--border-subtle)',
            color: '#f1f5f9',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.84rem',
            lineHeight: '1.6',
            overflowX: 'auto',
            whiteSpace: wrapLines ? 'pre-wrap' : 'pre',
            wordBreak: wrapLines ? 'break-all' : 'normal',
            minHeight: '380px',
          }}
        >
          {data.content || '(Empty file)'}
        </pre>
      )}
    </div>
  );
};
