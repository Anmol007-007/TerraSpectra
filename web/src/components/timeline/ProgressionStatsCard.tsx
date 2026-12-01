import React from "react";
import type { SpectralHealthSeries, TrendDirection } from "../../types/timeline";

export interface ProgressionStatsCardProps {
  series: SpectralHealthSeries;
}

const TREND_META: Record<
  TrendDirection,
  { arrow: string; label: string; badgeClass: string }
> = {
  improving: {
    arrow: "↗",
    label: "Improving",
    badgeClass: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  },
  stable: {
    arrow: "→",
    label: "Stable",
    badgeClass: "bg-slate-500/15 text-slate-300 border-slate-500/40",
  },
  declining: {
    arrow: "↘",
    label: "Declining",
    badgeClass: "bg-rose-500/15 text-rose-300 border-rose-500/40",
  },
};

export const ProgressionStatsCard: React.FC<ProgressionStatsCardProps> = React.memo(
  ({ series }) => {
    const trend = TREND_META[series.trend_direction];
    const latest = series.points[series.points.length - 1];

    return (
      <div
        className="rounded-lg bg-[#0b132b]/80 border border-[#3a506b]/70 p-2.5 flex flex-col gap-2"
        data-testid="progression-stats-card"
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Progression Summary
          </span>
          <span
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[11px] font-medium ${trend.badgeClass}`}
            data-testid="trend-arrow-badge"
            aria-label={`Spectral health trend: ${trend.label}`}
          >
            <span aria-hidden="true">{trend.arrow}</span>
            <span>{trend.label}</span>
          </span>
        </div>

        <div className="grid grid-cols-3 gap-2 text-xs">
          <div className="rounded bg-[#141d36] px-2 py-1.5 border border-[#3a506b]/40">
            <div className="text-[10px] text-slate-400">Health Δ</div>
            <div
              className={`font-mono font-semibold ${
                series.health_delta_pct < 0 ? "text-rose-400" : "text-emerald-400"
              }`}
              data-testid="progression-health-delta"
            >
              {series.health_delta_pct > 0 ? "+" : ""}
              {series.health_delta_pct.toFixed(1)}%
            </div>
          </div>

          <div className="rounded bg-[#141d36] px-2 py-1.5 border border-[#3a506b]/40">
            <div className="text-[10px] text-slate-400">Peak Risk</div>
            <div className="font-mono font-semibold text-[#f4a261]" data-testid="progression-peak-risk">
              {Math.round(series.peak_risk * 100)}%
            </div>
          </div>

          <div className="rounded bg-[#141d36] px-2 py-1.5 border border-[#3a506b]/40">
            <div className="text-[10px] text-slate-400">Risk Δ</div>
            <div className="font-mono font-semibold text-amber-300" data-testid="progression-acres-delta">
              {series.acres_delta >= 0 ? "+" : ""}
              {series.acres_delta.toFixed(1)} ac
            </div>
          </div>
        </div>

        {latest && (
          <div className="flex items-center justify-between text-[10px] text-slate-400 pt-0.5 border-t border-[#3a506b]/40">
            <span>Chlorophyll: {latest.chlorophyll_index.toFixed(2)}</span>
            <span>PRI: {latest.pri.toFixed(2)}</span>
            <span>Water Stress: {Math.round(latest.water_stress * 100)}%</span>
          </div>
        )}
      </div>
    );
  }
);

ProgressionStatsCard.displayName = "ProgressionStatsCard";
