import React from 'react';
import { RISK_BADGE_CLASSES, RISK_COLORS, RISK_LABELS } from '../utils/risk';
import type { RiskLevel } from '../types/routing';

interface RiskBadgeProps {
  level: RiskLevel;
  size?: 'sm' | 'md';
}

export const RiskBadge: React.FC<RiskBadgeProps> = ({ level, size = 'md' }) => {
  const padding = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs';
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold ${padding} ${RISK_BADGE_CLASSES[level]}`}
    >
      <span
        className="h-2 w-2 rounded-full shrink-0"
        style={{ backgroundColor: RISK_COLORS[level] }}
      />
      {RISK_LABELS[level]}
    </span>
  );
};
