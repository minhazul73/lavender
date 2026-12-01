import { useState, useCallback, useRef, useEffect } from 'react';

/**
 * Provides clipboard copy with a transient "copied" indicator per key.
 * `copiedKey` is set to the copied key string for 2 seconds, then reset to null.
 * `copyError` captures failures when clipboard access is unavailable or denied.
 */
export function useClipboard(): {
  copiedKey: string | null;
  copyError: string | null;
  copy: (text: string, key: string) => void;
} {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [copyError, setCopyError] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, []);

  const copy = useCallback((text: string, key: string) => {
    setCopyError(null);
    if (!navigator.clipboard?.writeText) {
      setCopiedKey(null);
      setCopyError('Clipboard API unavailable');
      return;
    }

    navigator.clipboard
      .writeText(text)
      .then(() => {
        if (timerRef.current) clearTimeout(timerRef.current);
        setCopiedKey(key);
        timerRef.current = setTimeout(() => setCopiedKey(null), 2000);
      })
      .catch((err: unknown) => {
        setCopiedKey(null);
        setCopyError(err instanceof Error ? err.message : 'Failed to copy to clipboard');
      });
  }, []);

  return { copiedKey, copyError, copy };
}
