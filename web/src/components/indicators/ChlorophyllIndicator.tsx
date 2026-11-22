import React from "react";

interface IndicatorProps {
  value: number; // e.g. delta % or index 0-1
  label?: string;
}

export const ChlorophyllIndicator: React.FC<IndicatorProps> = ({
  value = -25.0,
  label = "Chlorophyll Red-Edge Index",
}) => {
  const isHealthy = value >= -5;
  const isSevere = value < -20;

  return (
    <div
      data-testid="chlorophyll-indicator"
      className="p-2.5 bg-[#1f2a4a]/60 border border-[#3a506b]/40 rounded-lg space-y-1.5"
    >
      <div className="flex items-center justify-between text-xs">
        <span className="text-slate-300 font-medium">{label}</span>
        <span
          className={`font-mono font-bold ${
            isSevere ? "text-red-400" : isHealthy ? "text-emerald-400" : "text-amber-400"
          }`}
        >
          {value > 0 ? `+${value.toFixed(1)}%` : `${value.toFixed(1)}%`}
        </span>
      </div>
      <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
        <div
          className={`h-full transition-all duration-500 rounded-full ${
            isSevere ? "bg-red-500" : isHealthy ? "bg-emerald-500" : "bg-amber-500"
          }`}
          style={{ width: `${Math.min(100, Math.max(10, 100 + value))}%` }}
        />
      </div>
      <p className="text-[10px] text-slate-400">
        {isSevere
          ? "Critical 705nm red-edge shift: cellular chlorophyll breakdown"
          : "Normal photosynthetic absorption range"}
      </p>
    </div>
  );
};
