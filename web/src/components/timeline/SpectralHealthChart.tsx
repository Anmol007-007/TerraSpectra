import React, { useMemo } from "react";
import type { SpectralHealthPoint } from "../../types/timeline";

export interface SpectralHealthChartProps {
  points: SpectralHealthPoint[];
  selectedDate: string | null;
  onSelectDate: (date: string) => void;
  height?: number;
}

const CHART_W = 360;
const CHART_H = 110;
const PAD_X = 28;
const PAD_Y = 14;

export const SpectralHealthChart: React.FC<SpectralHealthChartProps> = React.memo(
  ({ points, selectedDate, onSelectDate, height = 110 }) => {
    const innerW = CHART_W - PAD_X * 2;
    const innerH = CHART_H - PAD_Y * 2;

    const coords = useMemo(() => {
      if (points.length === 0) return [];
      return points.map((pt, idx) => {
        const x =
          points.length === 1
            ? PAD_X + innerW / 2
            : PAD_X + (idx / (points.length - 1)) * innerW;
        const healthY = PAD_Y + (1 - Math.max(0, Math.min(1, pt.mean_health))) * innerH;
        const riskY = PAD_Y + (1 - Math.max(0, Math.min(1, pt.mean_risk))) * innerH;
        const ndviY = PAD_Y + (1 - Math.max(0, Math.min(1, pt.mean_ndvi))) * innerH;
        return { pt, idx, x, healthY, riskY, ndviY };
      });
    }, [points, innerW, innerH]);

    const activeCoord = useMemo(() => {
      if (coords.length === 0) return null;
      if (!selectedDate) return coords[coords.length - 1];
      return coords.find((c) => c.pt.date === selectedDate) ?? coords[coords.length - 1];
    }, [coords, selectedDate]);

    if (points.length === 0) {
      return (
        <div
          className="text-xs text-slate-400 py-4 text-center"
          data-testid="spectral-chart-empty"
        >
          No spectral health series available.
        </div>
      );
    }

    const buildPath = (key: "healthY" | "riskY" | "ndviY") =>
      coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c[key].toFixed(1)}`).join(" ");

    return (
      <div className="w-full" data-testid="spectral-health-chart">
        <div className="flex items-center justify-between mb-1.5 text-[11px] text-slate-300">
          <span className="font-semibold tracking-wide uppercase text-slate-400">
            Spectral Health Progression
          </span>
          <div className="flex items-center gap-3 text-[10px]">
            <span className="flex items-center gap-1 text-[#5bc0be]">
              <span className="w-2 h-0.5 bg-[#5bc0be] inline-block" /> Health
            </span>
            <span className="flex items-center gap-1 text-emerald-400">
              <span className="w-2 h-0.5 bg-emerald-400 inline-block" /> NDVI
            </span>
            <span className="flex items-center gap-1 text-[#f4a261]">
              <span className="w-2 h-0.5 bg-[#f4a261] inline-block" /> Risk
            </span>
          </div>
        </div>

        <svg
          viewBox={`0 0 ${CHART_W} ${CHART_H}`}
          style={{ height }}
          className="w-full overflow-visible select-none rounded bg-[#0b132b]/70 border border-[#3a506b]/60"
          role="img"
          aria-label="Spectral health, NDVI, and blight risk time-series chart"
        >
          {/* Horizontal reference gridlines */}
          {[0.25, 0.5, 0.75].map((tick) => {
            const y = PAD_Y + (1 - tick) * innerH;
            return (
              <line
                key={tick}
                x1={PAD_X}
                x2={CHART_W - PAD_X}
                y1={y}
                y2={y}
                stroke="#3a506b"
                strokeOpacity={0.35}
                strokeDasharray="3 3"
              />
            );
          })}

          {/* Series paths */}
          <path
            d={buildPath("ndviY")}
            fill="none"
            stroke="#34d399"
            strokeWidth={1.75}
            strokeDasharray="4 2"
            className="transition-all duration-300 ease-out"
          />
          <path
            d={buildPath("riskY")}
            fill="none"
            stroke="#f4a261"
            strokeWidth={2}
            className="transition-all duration-300 ease-out"
          />
          <path
            d={buildPath("healthY")}
            fill="none"
            stroke="#5bc0be"
            strokeWidth={2.25}
            className="transition-all duration-300 ease-out"
          />

          {/* Vertical scrubber synced with map & timeline slider */}
          {activeCoord && (
            <line
              x1={activeCoord.x}
              x2={activeCoord.x}
              y1={PAD_Y - 4}
              y2={CHART_H - PAD_Y + 4}
              stroke="#e2e8f0"
              strokeWidth={1.5}
              strokeDasharray="2 2"
              data-testid="chart-scrubber-line"
            />
          )}

          {/* Interactive data points */}
          {coords.map((c) => {
            const isSelected = activeCoord?.pt.date === c.pt.date;
            return (
              <g key={c.pt.date}>
                <circle
                  cx={c.x}
                  cy={c.healthY}
                  r={isSelected ? 5 : 3.2}
                  fill={isSelected ? "#5bc0be" : "#0b132b"}
                  stroke="#5bc0be"
                  strokeWidth={2}
                  className="cursor-pointer transition-all duration-200"
                  onClick={() => onSelectDate(c.pt.date)}
                  data-testid={`chart-point-${c.pt.date}`}
                  aria-label={`Select date ${c.pt.date}, health ${Math.round(c.pt.mean_health * 100)}%`}
                />
                <circle
                  cx={c.x}
                  cy={c.riskY}
                  r={isSelected ? 4 : 2.5}
                  fill="#f4a261"
                  className="cursor-pointer"
                  onClick={() => onSelectDate(c.pt.date)}
                />
              </g>
            );
          })}
        </svg>
      </div>
    );
  }
);

SpectralHealthChart.displayName = "SpectralHealthChart";
