import React from 'react';
import { Download, File } from 'lucide-react';
import type { FilePreviewResponse } from '../../api/types/storage';

export interface MediaFilePreviewProps {
  data: FilePreviewResponse | null;
  rawUrl: string;
  downloadUrl: string;
}

export const MediaFilePreview: React.FC<MediaFilePreviewProps> = ({
  data,
  rawUrl,
  downloadUrl,
}) => {
  if (data?.category === 'image') {
    return (
      <div className="image-preview-frame">
        <img src={rawUrl} alt={data.name} />
      </div>
    );
  }

  if (data?.category === 'video') {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', padding: '16px' }}>
        <video
          controls
          src={rawUrl}
          style={{
            maxWidth: '100%',
            maxHeight: '480px',
            borderRadius: 'var(--radius-md)',
            background: '#000',
          }}
        >
          <track kind="captions" />
        </video>
      </div>
    );
  }

  if (data?.category === 'audio') {
    return (
      <div style={{ padding: '40px', textAlign: 'center' }}>
        <audio controls src={rawUrl} style={{ width: '100%', maxWidth: '500px' }}>
          <track kind="captions" />
        </audio>
      </div>
    );
  }

  return (
    <div
      style={{
        padding: '60px',
        textAlign: 'center',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '16px',
      }}
    >
      <File size={52} color="var(--purple)" />
      <div>
        <h4 style={{ margin: '0 0 6px', fontSize: '1.1rem' }}>{data?.name}</h4>
        <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.85rem' }}>
          Binary or non-text file ({data?.size_human})
        </p>
      </div>
      <a href={downloadUrl} download className="btn btn-primary" style={{ textDecoration: 'none' }}>
        <Download size={16} />
        <span>Download File</span>
      </a>
    </div>
  );
};
