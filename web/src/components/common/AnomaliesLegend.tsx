import React from "react";

export const AnomaliesLegend: React.FC = () => {
  return (
    <div
      data-testid="anomalies-legend"
      className="p-3 bg-[#0b132b]/80 border border-[#3a506b]/40 rounded-lg space-y-2 text-xs"
    >
      <div className="font-semibold text-slate-200 flex items-center justify-between">
        <span>Biochemical Anomaly Indicators</span>
        <span className="text-[10px] text-slate-400">21-Day Pre-Visual Detection</span>
      </div>
      <div className="grid grid-cols-2 gap-2 text-[11px]">
        <div className="flex items-center space-x-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-red-500/80" />
          <span className="text-slate-300">Chlorophyll Red-Edge (705nm)</span>
        </div>
        <div className="flex items-center space-x-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-orange-500/80" />
          <span className="text-slate-300">PRI Xanthophyll (531nm)</span>
        </div>
        <div className="flex items-center space-x-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-cyan-500/80" />
          <span className="text-slate-300">Cell Water Deficit (970nm)</span>
        </div>
        <div className="flex items-center space-x-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-blue-500/80" />
          <span className="text-slate-300">SWIR Hydration (1450nm)</span>
        </div>
      </div>
    </div>
  );
};
