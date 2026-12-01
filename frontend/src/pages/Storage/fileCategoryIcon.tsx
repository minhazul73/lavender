import React from 'react';
import {
  Folder,
  FileCode,
  FileImage,
  FileVideo,
  FileAudio,
  FileArchive,
  FileText,
  Binary,
} from 'lucide-react';

export const getFileCategoryIcon = (category: string, isDir: boolean): React.ReactNode => {
  if (isDir) return <Folder size={18} className="cat-folder" />;
  switch (category) {
    case 'code':
      return <FileCode size={18} className="cat-code" />;
    case 'image':
      return <FileImage size={18} className="cat-image" />;
    case 'video':
      return <FileVideo size={18} className="cat-video" />;
    case 'audio':
      return <FileAudio size={18} className="cat-audio" />;
    case 'archive':
      return <FileArchive size={18} className="cat-archive" />;
    case 'document':
      return <FileText size={18} className="cat-document" />;
    case 'binary':
      return <Binary size={18} className="cat-binary" />;
    default:
      return <FileText size={18} className="cat-text" />;
  }
};
