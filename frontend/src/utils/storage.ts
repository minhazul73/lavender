export type DiskUsageTone = 'crit' | 'warn' | '';

export function getDiskUsageTone(pct: number): DiskUsageTone {
  if (pct > 85) return 'crit';
  if (pct > 70) return 'warn';
  return '';
}

export function getDiskUsageColor(pct: number): string {
  if (pct > 85) return '#f87171';
  if (pct > 70) return '#fbbf24';
  return 'var(--text-secondary)';
}
