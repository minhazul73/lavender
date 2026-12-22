import type { ServiceDetailData } from '../api/types/services';

export function getServiceStateTone(detail: ServiceDetailData): 'active' | 'failed' | 'inactive' {
  if (detail.active) return 'active';
  if (detail.active_state === 'failed') return 'failed';
  return 'inactive';
}

export function getServiceStateLabel(detail: ServiceDetailData): string {
  if (detail.active_state) {
    return detail.active_state.charAt(0).toUpperCase() + detail.active_state.slice(1);
  }
  return detail.active ? 'Active' : 'Inactive';
}

export function getServiceSinceLabel(detail: ServiceDetailData): string {
  if (detail.since) {
    return detail.since.split(';')[1]?.trim() || detail.since;
  }
  return detail.active ? 'Operational' : 'Not running';
}

export function formatServiceLogsBody(loading: boolean, logs: string[]): string {
  if (loading) return 'Fetching journalctl log entries…';
  if (logs.length > 0) return logs.join('\n');
  return 'No journal entries found for this service.';
}

export function formatLogEntry(item: unknown): string {
  if (typeof item === 'object' && item !== null) {
    const msg = (item as Record<string, unknown>).message;
    if (typeof msg === 'string' && msg.length > 0) return msg;
    if (
      (typeof msg === 'number' || typeof msg === 'boolean' || typeof msg === 'bigint') &&
      Boolean(msg)
    ) {
      return String(msg);
    }
    return JSON.stringify(item);
  }
  return String(item);
}

export function getServiceActiveClass(active: string): string {
  if (active === 'active') return 'status-active';
  if (active === 'failed') return 'status-failed';
  return 'status-inactive';
}
