import React from "react";
import type { AnomalySeverity } from "../../types/anomalies";

interface SeverityBadgeProps {
  severity: AnomalySeverity;
  size?: "sm" | "md";
}

const SEVERITY_CONFIG: Record<AnomalySeverity, { bg: string; text: string; border: string; label: string }> = {
  critical: {
    bg: "bg-red-500/20",
    text: "text-red-400",
    border: "border-red-500/40",
    label: "Critical",
  },
  high: {
    bg: "bg-orange-500/20",
    text: "text-orange-400",
    border: "border-orange-500/40",
    label: "High",
  },
  medium: {
    bg: "bg-yellow-500/20",
    text: "text-yellow-400",
    border: "border-yellow-500/40",
    label: "Medium",
  },
  low: {
    bg: "bg-emerald-500/20",
    text: "text-emerald-400",
    border: "border-emerald-500/40",
    label: "Low",
  },
};

export const SeverityBadge: React.FC<SeverityBadgeProps> = ({ severity, size = "sm" }) => {
  const config = SEVERITY_CONFIG[severity] || SEVERITY_CONFIG.medium;
  const padding = size === "sm" ? "px-1.5 py-0.5 text-[10px]" : "px-2.5 py-1 text-xs";

  return (
    <span
      data-testid={`severity-badge-${severity}`}
      className={`inline-flex items-center font-semibold uppercase tracking-wider rounded border ${config.bg} ${config.text} ${config.border} ${padding}`}
    >
      <span className="w-1.5 h-1.5 rounded-full mr-1.5 bg-current animate-pulse" />
      {config.label}
    </span>
  );
};
