import { describe, expect, it } from 'vitest';
import { getDiskUsageColor, getDiskUsageTone } from './storageUtils';

describe('storageUtils', () => {
  it('maps disk usage percentages to bar tones', () => {
    expect(getDiskUsageTone(95)).toBe('crit');
    expect(getDiskUsageTone(85)).toBe('warn');
    expect(getDiskUsageTone(75)).toBe('warn');
    expect(getDiskUsageTone(70)).toBe('');
    expect(getDiskUsageTone(10)).toBe('');
  });

  it('maps disk usage percentages to display colors', () => {
    expect(getDiskUsageColor(95)).toBe('#f87171');
    expect(getDiskUsageColor(85)).toBe('#fbbf24');
    expect(getDiskUsageColor(75)).toBe('#fbbf24');
    expect(getDiskUsageColor(70)).toBe('var(--text-secondary)');
    expect(getDiskUsageColor(10)).toBe('var(--text-secondary)');
  });
});
