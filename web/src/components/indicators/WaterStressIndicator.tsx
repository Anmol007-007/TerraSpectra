import React from "react";

interface IndicatorProps {
  value: number;
  label?: string;
}

export const WaterStressIndicator: React.FC<IndicatorProps> = ({
  value = -18.2,
  label = "Mesophyll Water Index (NDWI)",
}) => {
  const isSevere = value < -15;

  return (
    <div
      data-testid="water-stress-indicator"
      className="p-2.5 bg-[#1f2a4a]/60 border border-[#3a506b]/40 rounded-lg space-y-1.5"
    >
      <div className="flex items-center justify-between text-xs">
        <span className="text-slate-300 font-medium">{label}</span>
        <span
          className={`font-mono font-bold ${
            isSevere ? "text-orange-400" : "text-cyan-400"
          }`}
        >
          {value > 0 ? `+${value.toFixed(1)}%` : `${value.toFixed(1)}%`}
        </span>
      </div>
      <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
        <div
          className={`h-full transition-all duration-500 rounded-full ${
            isSevere ? "bg-orange-500" : "bg-cyan-500"
          }`}
          style={{ width: `${Math.min(100, Math.max(10, 100 + value))}%` }}
        />
      </div>
      <p className="text-[10px] text-slate-400">
        {isSevere
          ? "970nm & 1200nm water overtone drop: turgor loss"
          : "Adequate cellular hydration level"}
      </p>
    </div>
  );
};
