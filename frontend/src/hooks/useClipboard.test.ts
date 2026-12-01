import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useClipboard } from './useClipboard';

describe('useClipboard', () => {
  const originalClipboard = navigator.clipboard;

  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: originalClipboard,
    });
  });

  it('sets copiedKey on success, returns true, and resets after timeout', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    const { result } = renderHook(() => useClipboard());

    let ok = false;
    await act(async () => {
      ok = await result.current.copy('192.168.1.1', 'ip');
    });

    expect(ok).toBe(true);
    expect(writeText).toHaveBeenCalledWith('192.168.1.1');
    expect(result.current.copiedKey).toBe('ip');
    expect(result.current.copyError).toBeNull();

    act(() => {
      vi.advanceTimersByTime(2000);
    });

    expect(result.current.copiedKey).toBeNull();
  });

  it('catches clipboard writeText rejection, returns false, and sets copyError', async () => {
    const writeText = vi.fn().mockRejectedValue(new Error('Permission denied'));
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    const { result } = renderHook(() => useClipboard());

    let ok = true;
    await act(async () => {
      ok = await result.current.copy('secret', 'key-1');
    });

    expect(ok).toBe(false);
    expect(result.current.copiedKey).toBeNull();
    expect(result.current.copyError).toBe('Permission denied');
  });

  it('returns false and sets copyError when clipboard API is unavailable', async () => {
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: undefined,
    });

    const { result } = renderHook(() => useClipboard());

    let ok = true;
    await act(async () => {
      ok = await result.current.copy('secret', 'key-2');
    });

    expect(ok).toBe(false);
    expect(result.current.copiedKey).toBeNull();
    expect(result.current.copyError).toBe('Clipboard API unavailable');
  });
});
