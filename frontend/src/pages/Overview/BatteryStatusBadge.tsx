import React from 'react';

export interface BatteryStatusBadgeProps {
  badgeClass: string;
  badgeText: string;
}

export const BatteryStatusBadge: React.FC<BatteryStatusBadgeProps> = ({
  badgeClass,
  badgeText,
}) => (
  <span className={`batt-badge ${badgeClass}`} id="batt-badge">
    <span className="batt-badge-dot" />
    <span>{badgeText}</span>
  </span>
);
