import { describe, expect, it } from 'vitest';
import { getMemoryBarTone, getMetricTierClass } from './processes';

describe('process utils', () => {
  it('maps metric flags to tier classes', () => {
    expect(getMetricTierClass(true, true)).toBe('crit');
    expect(getMetricTierClass(true, false)).toBe('crit');
    expect(getMetricTierClass(false, true)).toBe('warn');
    expect(getMetricTierClass(false, false)).toBe('');
  });

  it('maps memory usage percentages to bar tones', () => {
    expect(getMemoryBarTone(90)).toBe('crit');
    expect(getMemoryBarTone(85)).toBe('warn');
    expect(getMemoryBarTone(71)).toBe('warn');
    expect(getMemoryBarTone(70)).toBe('');
    expect(getMemoryBarTone(20)).toBe('');
  });
});
