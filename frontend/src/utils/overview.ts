export function getCoreUsageClass(usageVal: number): string {
  if (usageVal > 85) return ' crit';
  if (usageVal > 70) return ' warn';
  return '';
}

export function getLoadColor(cpuLoad5: number): string {
  if (cpuLoad5 > 7) return 'var(--red)';
  if (cpuLoad5 > 3) return 'var(--yellow)';
  return 'inherit';
}

export function getFallbackCoreUsage(coreIndex: number): number {
  if (coreIndex === 7) return 28.6;
  if (coreIndex === 2) return 5.3;
  if (coreIndex === 4 || coreIndex === 5) return 3.7;
  return 0;
}

export function getLogDotColor(level: string): string {
  if (level === 'error') return 'var(--red)';
  if (level === 'warning') return 'var(--yellow)';
  return 'var(--green)';
}

export function getStorageBarClass(pct: number): string {
  if (pct > 90) return ' crit';
  if (pct > 80) return ' warn';
  return '';
}
