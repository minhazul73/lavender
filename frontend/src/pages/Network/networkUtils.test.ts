import { describe, expect, it } from 'vitest';
import {
  formatLatencyMs,
  getDnsLatencyClass,
  getDnsProviderBadgeClass,
  getHealthBadgeClass,
  getInterfaceIpv4Addresses,
  getNetworkStatusSubtext,
  getWifiSignalClass,
} from './networkUtils';

describe('networkUtils', () => {
  it('maps health check statuses to badge classes', () => {
    expect(getHealthBadgeClass('success')).toBe('status-active');
    expect(getHealthBadgeClass('error')).toBe('status-inactive');
    expect(getHealthBadgeClass('testing')).toBe('badge-neutral');
    expect(getHealthBadgeClass('untested')).toBe('badge-neutral');
  });

  it('formats latency with fallback and handles missing values', () => {
    expect(formatLatencyMs(12.34)).toBe('12.3 ms');
    expect(formatLatencyMs(null, 8.5)).toBe('8.5 ms');
    expect(formatLatencyMs(0)).toBe('0.0 ms');
    expect(formatLatencyMs(undefined, null)).toBe('—');
  });

  it('maps DNS provider names to badge classes', () => {
    expect(getDnsProviderBadgeClass('Google Public DNS')).toBe('provider-google');
    expect(getDnsProviderBadgeClass('Cloudflare')).toBe('provider-cloudflare');
    expect(getDnsProviderBadgeClass('Quad9')).toBe('provider-quad9');
    expect(getDnsProviderBadgeClass('Local Router')).toBe('');
  });

  it('maps DNS latency to color classes', () => {
    expect(getDnsLatencyClass(20)).toBe('text-green');
    expect(getDnsLatencyClass(50)).toBe('text-yellow');
    expect(getDnsLatencyClass(149)).toBe('text-yellow');
    expect(getDnsLatencyClass(150)).toBe('text-red');
  });

  it('maps Wi-Fi signal strength to quality classes', () => {
    expect(getWifiSignalClass(80)).toBe('good');
    expect(getWifiSignalClass(65)).toBe('good');
    expect(getWifiSignalClass(50)).toBe('warn');
    expect(getWifiSignalClass(35)).toBe('warn');
    expect(getWifiSignalClass(20)).toBe('crit');
  });

  it('builds network status subtext', () => {
    expect(getNetworkStatusSubtext(false)).toBe('No default route');
    expect(
      getNetworkStatusSubtext(true, {
        wifi_connected: true,
        wifi_ssid: 'HomeNet',
        wifi_signal: 78,
      })
    ).toBe('Wi-Fi: HomeNet (78%)');
    expect(
      getNetworkStatusSubtext(true, {
        wifi_connected: true,
        wifi_ssid: 'HomeNet',
      })
    ).toBe('Wi-Fi: HomeNet');
    expect(getNetworkStatusSubtext(true, { primary_type: 'WireGuard' })).toBe('WireGuard active');
    expect(getNetworkStatusSubtext(true)).toBe('Ethernet active');
  });

  it('extracts IPv4 addresses from structured, ip, or addresses fields', () => {
    expect(
      getInterfaceIpv4Addresses({
        name: 'eth0',
        ipv4: [{ address: '10.0.0.1', cidr: '10.0.0.1/24' }],
      })
    ).toEqual([{ address: '10.0.0.1', cidr: '10.0.0.1/24' }]);

    expect(getInterfaceIpv4Addresses({ name: 'eth0', ip: '192.168.1.2' })).toEqual([
      { address: '192.168.1.2', cidr: '192.168.1.2' },
    ]);

    expect(
      getInterfaceIpv4Addresses({
        name: 'eth0',
        addresses: ['192.168.1.5/24', 'fe80::1/64'],
      })
    ).toEqual([{ address: '192.168.1.5', cidr: '192.168.1.5/24' }]);
  });
});
