import React from "react";
import type { CompareMode, TimelinePoint } from "../../types/timeline";

export interface CompareOverlayProps {
  mode: CompareMode;
  beforePoint: TimelinePoint | null;
  afterPoint: TimelinePoint | null;
  swipePosition: number;
  onSwipeChange: (pos: number) => void;
  onClose: () => void;
}

export const CompareOverlay: React.FC<CompareOverlayProps> = React.memo(
  ({ mode, beforePoint, afterPoint, swipePosition, onSwipeChange, onClose }) => {
    if (mode === "off") return null;

    const beforeHealth = beforePoint ? `${Math.round(beforePoint.mean_health * 100)}%` : "--";
    const afterHealth = afterPoint ? `${Math.round(afterPoint.mean_health * 100)}%` : "--";
    const beforeRisk = beforePoint ? `${beforePoint.acres_at_risk.toFixed(1)} ac` : "--";
    const afterRisk = afterPoint ? `${afterPoint.acres_at_risk.toFixed(1)} ac` : "--";

    if (mode === "side-by-side") {
      return (
        <div
          className="pointer-events-none absolute inset-0 z-20 flex"
          data-testid="compare-side-by-side"
          aria-label="Side-by-side acquisition comparison"
        >
          <div className="flex-1 border-r-2 border-[#5bc0be]/80 bg-[#0b132b]/15 p-3 flex flex-col justify-between">
            <div className="pointer-events-auto inline-flex items-center gap-2 self-start rounded-md bg-[#0b132b]/90 border border-[#3a506b] px-2.5 py-1.5 text-xs">
              <span className="uppercase text-[10px] tracking-wider text-slate-400">Before</span>
              <span className="font-mono font-semibold text-slate-100">
                {beforePoint?.date ?? "Baseline"}
              </span>
              <span className="font-mono text-[#5bc0be]">Health {beforeHealth}</span>
              <span className="font-mono text-[#f4a261]">{beforeRisk}</span>
            </div>
          </div>

          <div className="flex-1 bg-rose-950/10 p-3 flex flex-col justify-between items-end">
            <div className="pointer-events-auto inline-flex items-center gap-2 rounded-md bg-[#0b132b]/90 border border-[#3a506b] px-2.5 py-1.5 text-xs">
              <span className="uppercase text-[10px] tracking-wider text-slate-400">After</span>
              <span className="font-mono font-semibold text-slate-100">
                {afterPoint?.date ?? "Current"}
              </span>
              <span className="font-mono text-[#5bc0be]">Health {afterHealth}</span>
              <span className="font-mono text-[#f4a261]">{afterRisk}</span>
              <button
                type="button"
                onClick={onClose}
                aria-label="Exit compare mode"
                className="ml-1 px-1.5 py-0.5 rounded bg-[#1c2541] hover:bg-[#3a506b] text-slate-200 text-[11px]"
              >
                ×
              </button>
            </div>
          </div>
        </div>
      );
    }

    return (
      <div
        className="pointer-events-none absolute inset-0 z-20 overflow-hidden"
        data-testid="compare-swipe-view"
        aria-label="Before and after swipe comparison"
      >
        {/* Clipped Before Layer */}
        <div
          className="absolute inset-0 bg-[#0b132b]/20 transition-all duration-75"
          style={{ clipPath: `inset(0 ${100 - swipePosition}% 0 0)` }}
        >
          <div className="m-3 inline-flex items-center gap-2 rounded-md bg-[#0b132b]/90 border border-[#3a506b] px-2.5 py-1 text-xs">
            <span className="uppercase text-[10px] text-slate-400">Before</span>
            <span className="font-mono font-semibold text-slate-100">
              {beforePoint?.date ?? "Baseline"}
            </span>
            <span className="font-mono text-[#5bc0be]">{beforeHealth}</span>
          </div>
        </div>

        {/* After Badge */}
        <div className="absolute top-3 right-3 pointer-events-auto inline-flex items-center gap-2 rounded-md bg-[#0b132b]/90 border border-[#3a506b] px-2.5 py-1 text-xs">
          <span className="uppercase text-[10px] text-slate-400">After</span>
          <span className="font-mono font-semibold text-slate-100">
            {afterPoint?.date ?? "Current"}
          </span>
          <span className="font-mono text-[#f4a261]">{afterRisk}</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Exit compare mode"
            className="ml-1 px-1.5 py-0.5 rounded bg-[#1c2541] hover:bg-[#3a506b] text-slate-200 text-[11px]"
          >
            ×
          </button>
        </div>

        {/* Vertical Swipe Divider */}
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-[#5bc0be] shadow-[0_0_8px_rgba(91,192,190,0.8)]"
          style={{ left: `${swipePosition}%` }}
        >
          <div className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 w-7 h-7 rounded-full bg-[#141d36] border-2 border-[#5bc0be] flex items-center justify-center text-[10px] text-[#5bc0be] font-bold shadow">
            ⇄
          </div>
        </div>

        {/* Interactive Accessible Range Control */}
        <input
          type="range"
          min={0}
          max={100}
          value={swipePosition}
          onChange={(e) => onSwipeChange(Number(e.target.value))}
          aria-label="Before and after comparison swipe"
          data-testid="compare-swipe-slider"
          className="pointer-events-auto absolute inset-x-0 bottom-4 mx-auto w-64 accent-[#5bc0be] cursor-ew-resize"
        />
      </div>
    );
  }
);

CompareOverlay.displayName = "CompareOverlay";
