import type { RiskLevel } from '../types/routing';

export const RISK_COLORS: Record<RiskLevel, string> = {
  LOW: '#16A34A',
  MODERATE: '#EAB308',
  HIGH: '#F97316',
  SEVERE: '#DC2626',
  NO_TRAVEL: '#7F1D1D',
  UNAVAILABLE: '#64748B',
};

export const RISK_LABELS: Record<RiskLevel, string> = {
  LOW: 'Low Risk',
  MODERATE: 'Moderate Risk',
  HIGH: 'High Risk',
  SEVERE: 'Severe Risk',
  NO_TRAVEL: 'No Travel',
  UNAVAILABLE: 'Forecast Unavailable',
};

export const RISK_BADGE_CLASSES: Record<RiskLevel, string> = {
  LOW: 'bg-green-100 text-green-800 border-green-300',
  MODERATE: 'bg-yellow-100 text-yellow-800 border-yellow-300',
  HIGH: 'bg-orange-100 text-orange-800 border-orange-300',
  SEVERE: 'bg-red-100 text-red-800 border-red-300',
  NO_TRAVEL: 'bg-red-950 text-red-100 border-red-900',
  UNAVAILABLE: 'bg-slate-100 text-slate-700 border-slate-300',
};

export const ROUTE_COLORS: Record<number, string> = {
  1: '#0284C7', // Cobalt Blue
  2: '#0D9488', // Teal
  3: '#7C3AED', // Indigo / Violet
};

export function formatDuration(minutes: number): string {
  const total = Math.max(0, Math.round(minutes));
  const hrs = Math.floor(total / 60);
  const mins = total % 60;
  if (hrs === 0) return `${mins}m`;
  return `${hrs}h ${mins}m`;
}

export function formatDateTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function formatWeight(lbs: number): string {
  return `${lbs.toLocaleString()} lb`;
}
