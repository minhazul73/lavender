export function getMetricTierClass(isHigh: boolean, isWarn: boolean): string {
  if (isHigh) return 'crit';
  if (isWarn) return 'warn';
  return '';
}

export function getMemoryBarTone(memPercent: number): string {
  if (memPercent > 85) return 'crit';
  if (memPercent > 70) return 'warn';
  return '';
}
