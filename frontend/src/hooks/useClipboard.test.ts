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

  it('sets copiedKey on success and resets after timeout', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    const { result } = renderHook(() => useClipboard());

    await act(async () => {
      result.current.copy('192.168.1.1', 'ip');
      await Promise.resolve();
    });

    expect(writeText).toHaveBeenCalledWith('192.168.1.1');
    expect(result.current.copiedKey).toBe('ip');
    expect(result.current.copyError).toBeNull();

    act(() => {
      vi.advanceTimersByTime(2000);
    });

    expect(result.current.copiedKey).toBeNull();
  });

  it('catches clipboard writeText rejection and sets copyError', async () => {
    const writeText = vi.fn().mockRejectedValue(new Error('Permission denied'));
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    });

    const { result } = renderHook(() => useClipboard());

    await act(async () => {
      result.current.copy('secret', 'key-1');
      await Promise.resolve();
    });

    expect(result.current.copiedKey).toBeNull();
    expect(result.current.copyError).toBe('Permission denied');
  });

  it('sets copyError when clipboard API is unavailable', () => {
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: undefined,
    });

    const { result } = renderHook(() => useClipboard());

    act(() => {
      result.current.copy('secret', 'key-2');
    });

    expect(result.current.copiedKey).toBeNull();
    expect(result.current.copyError).toBe('Clipboard API unavailable');
  });
});
