import React from "react";

export interface RiskThresholdSliderProps {
  threshold: number;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
}

export const RiskThresholdSlider: React.FC<RiskThresholdSliderProps> = ({
  threshold,
  onChange,
  min = 0.1,
  max = 0.9,
  step = 0.05,
}) => {
  return (
    <div className="p-3 bg-[#1f2a4a]/50 rounded-lg border border-[#3a506b]/40 space-y-2">
      <div className="flex items-center justify-between text-xs">
        <label htmlFor="risk-threshold-slider" className="font-semibold text-slate-200">
          Risk Cutoff Threshold
        </label>
        <span className="font-mono text-sm font-bold text-[#5bc0be] bg-[#0b132b] px-2 py-0.5 rounded border border-[#3a506b]">
          {threshold.toFixed(2)}
        </span>
      </div>

      <input
        id="risk-threshold-slider"
        type="range"
        min={min}
        max={max}
        step={step}
        value={threshold}
        onChange={(e) => onChange(parseFloat(e.target.value))}
        className="w-full h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-[#5bc0be]"
        aria-label="Adjust disease risk sensitivity cutoff threshold"
      />

      <div className="flex justify-between text-[10px] text-slate-400">
        <span>Higher Recall (0.10)</span>
        <span>Default (0.50)</span>
        <span>Higher Precision (0.90)</span>
      </div>

      <div className="flex space-x-1.5 pt-1">
        {[
          { label: "Early Alert", val: 0.35 },
          { label: "Balanced", val: 0.50 },
          { label: "Action Confirmed", val: 0.70 },
        ].map((preset) => (
          <button
            key={preset.label}
            type="button"
            onClick={() => onChange(preset.val)}
            className={`text-[10px] px-2 py-1 rounded transition-colors font-medium ${
              Math.abs(threshold - preset.val) < 0.02
                ? "bg-[#5bc0be] text-[#0b132b] font-semibold"
                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
            }`}
          >
            {preset.label}
          </button>
        ))}
      </div>
    </div>
  );
};
