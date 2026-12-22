import type { NetworkInterfaceItem, NetworkSummaryResponse } from '../../api/types/network';
import type { HealthCheckState } from './ConnectivityTab';

export function getHealthBadgeClass(status: HealthCheckState['status']): string {
  if (status === 'success') return 'status-active';
  if (status === 'error') return 'status-inactive';
  return 'badge-neutral';
}

export function formatLatencyMs(
  primary?: number | null,
  fallback?: number | null
): string {
  const value = primary ?? fallback;
  if (value === undefined || value === null) return '—';
  return `${value.toFixed(1)} ms`;
}

export function getDnsProviderBadgeClass(provider: string): string {
  if (provider.includes('Google')) return 'provider-google';
  if (provider.includes('Cloudflare')) return 'provider-cloudflare';
  if (provider.includes('Quad9')) return 'provider-quad9';
  return '';
}

export function getDnsLatencyClass(ms: number): string {
  if (ms < 50) return 'text-green';
  if (ms < 150) return 'text-yellow';
  return 'text-red';
}

export function getWifiSignalClass(signalPercent: number): string {
  if (signalPercent >= 65) return 'good';
  if (signalPercent >= 35) return 'warn';
  return 'crit';
}

export function getNetworkStatusSubtext(
  isOnline: boolean,
  summary?: NetworkSummaryResponse['summary']
): string {
  if (!isOnline) return 'No default route';
  if (summary?.wifi_connected && summary.wifi_ssid) {
    const signalSuffix = summary.wifi_signal ? ` (${summary.wifi_signal}%)` : '';
    return `Wi-Fi: ${summary.wifi_ssid}${signalSuffix}`;
  }
  return `${summary?.primary_type ?? 'Ethernet'} active`;
}

export function getInterfaceIpv4Addresses(
  iface: NetworkInterfaceItem
): Array<{ address: string; cidr: string }> {
  if (iface.ipv4 && iface.ipv4.length > 0) return iface.ipv4;
  if (iface.ip) return [{ address: iface.ip, cidr: iface.ip }];
  return (iface.addresses ?? [])
    .filter((a) => !a.includes(':'))
    .map((a) => ({ address: a.split('/')[0], cidr: a }));
}
