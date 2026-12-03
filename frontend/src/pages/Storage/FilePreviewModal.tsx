import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { api } from '../../api/client';
import type { FilePreviewResponse } from '../../api/types/storage';
import { useOptionalAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { FilePreviewHeader } from './FilePreviewHeader';
import { MediaFilePreview } from './MediaFilePreview';
import { TextFilePreview } from './TextFilePreview';

interface FilePreviewModalProps {
  isOpen: boolean;
  filePath: string | null;
  onClose: () => void;
  onSaveSuccess?: () => void;
}

export const FilePreviewModal: React.FC<FilePreviewModalProps> = ({
  isOpen,
  filePath,
  onClose,
  onSaveSuccess,
}) => {
  const { addToast } = useToast();
  const auth = useOptionalAuth();
  const session = auth?.session;
  const isElevated = Boolean(auth?.isElevated);
  const [data, setData] = useState<FilePreviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [isEditing, setIsEditing] = useState(false);
  const [editContent, setEditContent] = useState('');
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [wrapLines, setWrapLines] = useState(true);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const indentTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
      if (indentTimerRef.current) clearTimeout(indentTimerRef.current);
    };
  }, []);

  const canEdit = Boolean(
    data?.is_text && (data?.is_writable || session?.is_admin || isElevated || session?.can_elevate)
  );

  useEffect(() => {
    if (!isOpen || !filePath) {
      setData(null);
      setIsEditing(false);
      setError(null);
      return;
    }

    let isMounted = true;
    setLoading(true);
    setError(null);

    api
      .get<FilePreviewResponse>(`/api/storage/file/view?path=${encodeURIComponent(filePath)}`)
      .then((res) => {
        if (!isMounted) return;
        setData(res);
        setEditContent(res.content || '');
      })
      .catch((err: unknown) => {
        if (!isMounted) return;
        const msg = err instanceof Error ? err.message : 'Failed to inspect file';
        setError(msg);
      })
      .finally(() => {
        if (isMounted) setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [isOpen, filePath]);

  if (!isOpen || !filePath) return null;

  const handleCopyContent = async () => {
    const textToCopy = isEditing ? editContent : data?.content || '';
    if (!textToCopy) return;
    try {
      await navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
      copyTimerRef.current = setTimeout(() => setCopied(false), 2000);
      addToast('File content copied to clipboard', 'info');
    } catch {
      addToast('Failed to copy to clipboard', 'error');
    }
  };

  const handleSave = async () => {
    if (!filePath) return;
    setSaving(true);
    try {
      await api.post('/api/storage/file/save', {
        path: filePath,
        content: editContent,
      });
      addToast('File saved successfully', 'success');
      setIsEditing(false);
      if (data) {
        setData({
          ...data,
          content: editContent,
          size: new Blob([editContent]).size,
          line_count: editContent.split('\n').length,
        });
      }
      onSaveSuccess?.();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to save changes';
      addToast(msg, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 's') {
      e.preventDefault();
      handleSave().catch(() => {});
    } else if (e.key === 'Tab') {
      e.preventDefault();
      const textarea = e.currentTarget;
      const start = textarea.selectionStart;
      const end = textarea.selectionEnd;
      const val = textarea.value;
      setEditContent(val.substring(0, start) + '  ' + val.substring(end));
      if (indentTimerRef.current) clearTimeout(indentTimerRef.current);
      indentTimerRef.current = setTimeout(() => {
        if (textareaRef.current) {
          textareaRef.current.selectionStart = textareaRef.current.selectionEnd = start + 2;
        }
      }, 0);
    }
  };

  const rawUrl = `/api/storage/file/raw?path=${encodeURIComponent(filePath)}`;
  const downloadUrl = `/api/storage/file/raw?path=${encodeURIComponent(filePath)}&download=true`;
  const showElevatedBadge = Boolean(!data?.is_writable || session?.is_admin || isElevated);

  const renderBody = () => {
    if (loading) {
      return (
        <div style={{ padding: '60px', textAlign: 'center', color: 'var(--text-muted)' }}>
          Loading file preview…
        </div>
      );
    }
    if (error) {
      return (
        <div
          style={{
            padding: '40px',
            textAlign: 'center',
            color: '#f87171',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: '12px',
          }}
        >
          <AlertTriangle size={36} />
          <div>{error}</div>
        </div>
      );
    }
    if (data?.is_text && data.category !== 'image' && data.category !== 'video' && data.category !== 'audio') {
      return (
        <TextFilePreview
          data={data}
          isEditing={isEditing}
          editContent={editContent}
          wrapLines={wrapLines}
          showElevatedBadge={showElevatedBadge}
          textareaRef={textareaRef}
          onChangeContent={setEditContent}
          onKeyDown={handleKeyDown}
        />
      );
    }
    return <MediaFilePreview data={data} rawUrl={rawUrl} downloadUrl={downloadUrl} />;
  };

  return (
    <div
      className="preview-modal-overlay"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="preview-modal-dialog" role="dialog" aria-modal="true">
        <FilePreviewHeader
          filePath={filePath}
          data={data}
          canEdit={canEdit}
          isEditing={isEditing}
          saving={saving}
          copied={copied}
          wrapLines={wrapLines}
          downloadUrl={downloadUrl}
          onToggleWrap={() => setWrapLines(!wrapLines)}
          onCopy={() => {
            handleCopyContent().catch(() => {});
          }}
          onStartEdit={() => setIsEditing(true)}
          onSave={() => {
            handleSave().catch(() => {});
          }}
          onCancelEdit={() => {
            setEditContent(data?.content || '');
            setIsEditing(false);
          }}
          onClose={onClose}
        />
        <div className="preview-modal-body">{renderBody()}</div>
      </div>
    </div>
  );
};
