import { describe, expect, it } from 'vitest';
import type { ServiceDetailData } from '../api/types/services';
import {
  formatLogEntry,
  formatServiceLogsBody,
  getServiceActiveClass,
  getServiceSinceLabel,
  getServiceStateLabel,
  getServiceStateTone,
} from './services';

const baseDetail: ServiceDetailData = {
  name: 'sshd.service',
  user: false,
  output: '',
  active: false,
  active_state: 'inactive',
  sub_state: 'dead',
  description: '',
  unit_file_state: 'enabled',
  since: '',
  tasks: '',
  main_pid: null,
  process_name: '',
  memory: '',
  cpu: '',
  docs: '',
};

describe('service utils', () => {
  it('maps service detail to state tones', () => {
    expect(getServiceStateTone({ ...baseDetail, active: true, active_state: 'active' })).toBe('active');
    expect(getServiceStateTone({ ...baseDetail, active: false, active_state: 'failed' })).toBe('failed');
    expect(getServiceStateTone({ ...baseDetail, active: false, active_state: 'inactive' })).toBe('inactive');
  });

  it('formats service state labels', () => {
    expect(getServiceStateLabel({ ...baseDetail, active_state: 'reloading' })).toBe('Reloading');
    expect(getServiceStateLabel({ ...baseDetail, active: true, active_state: '' })).toBe('Active');
    expect(getServiceStateLabel({ ...baseDetail, active: false, active_state: '' })).toBe('Inactive');
  });

  it('formats service since labels', () => {
    expect(getServiceSinceLabel({ ...baseDetail, since: 'Mon 2026-01-01; 2h ago' })).toBe('2h ago');
    expect(getServiceSinceLabel({ ...baseDetail, since: '2026-01-01' })).toBe('2026-01-01');
    expect(getServiceSinceLabel({ ...baseDetail, active: true, since: '' })).toBe('Operational');
    expect(getServiceSinceLabel({ ...baseDetail, active: false, since: '' })).toBe('Not running');
  });

  it('formats service logs body', () => {
    expect(formatServiceLogsBody(true, ['ignored'])).toBe('Fetching journalctl log entries…');
    expect(formatServiceLogsBody(false, ['line 1', 'line 2'])).toBe('line 1\nline 2');
    expect(formatServiceLogsBody(false, [])).toBe('No journal entries found for this service.');
  });

  it('formats log entries safely', () => {
    expect(formatLogEntry({ message: 'Started' })).toBe('Started');
    expect(formatLogEntry({ message: 42 })).toBe('42');
    expect(formatLogEntry({ message: { nested: true } })).toBe('{"message":{"nested":true}}');
    expect(formatLogEntry({ message: '' })).toBe('{"message":""}');
    expect(formatLogEntry({ code: 42 })).toBe('{"code":42}');
    expect(formatLogEntry('plain text')).toBe('plain text');
  });

  it('maps active state names to CSS classes', () => {
    expect(getServiceActiveClass('active')).toBe('status-active');
    expect(getServiceActiveClass('failed')).toBe('status-failed');
    expect(getServiceActiveClass('inactive')).toBe('status-inactive');
  });
});
