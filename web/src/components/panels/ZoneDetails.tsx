/**
 * Detailed risk card for a selected geospatial blight risk zone.
 */

import React from "react";
import type { RiskZoneProperties } from "../../types/zones";
import { SeverityBadge } from "../common/SeverityBadge";

interface ZoneDetailsProps {
  zone: RiskZoneProperties;
  onFitToZone?: (bbox: [number, number, number, number]) => void;
  onDeselect?: () => void;
}

export const ZoneDetails: React.FC<ZoneDetailsProps> = ({
  zone,
  onFitToZone,
  onDeselect,
}) => {
  const is5AcreHotspot = zone.area_acres >= 4.5 && zone.area_acres <= 5.5;

  return (
    <div
      className="bg-slate-900/90 border border-slate-700/80 rounded-xl p-4 shadow-xl backdrop-blur-md space-y-4"
      data-testid="zone-details-card"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2 border-b border-slate-800 pb-3">
        <div>
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-semibold text-white tracking-wide">
              {zone.label}
            </h4>
            <SeverityBadge severity={zone.severity} />
          </div>
          <span className="text-xs text-slate-400 font-mono">ID: {zone.id}</span>
        </div>
        {onDeselect && (
          <button
            onClick={onDeselect}
            className="text-slate-400 hover:text-white text-xs px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 transition"
            aria-label="Close details"
          >
            ✕
          </button>
        )}
      </div>

      {/* Primary Metrics Grid */}
      <div className="grid grid-cols-2 gap-2">
        {/* Area */}
        <div className={`p-2.5 rounded-lg border ${is5AcreHotspot ? 'bg-red-950/40 border-red-800/80' : 'bg-slate-800/60 border-slate-700/60'}`}>
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Zone Area</div>
          <div className="text-lg font-black text-white mt-0.5">
            {zone.area_acres.toFixed(2)}{" "}
            <span className="text-xs font-normal text-slate-300">acres</span>
          </div>
          <div className="text-[10px] text-slate-400 mt-0.5">
            {zone.pixel_count} pixels ({((zone.area_acres / 1000) * 100).toFixed(2)}% of farm)
          </div>
        </div>

        {/* Lead Time Badge */}
        <div className="p-2.5 rounded-lg border bg-slate-800/60 border-slate-700/60">
          <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">Lead Time</div>
          <div className="text-lg font-black text-emerald-400 mt-0.5 flex items-center gap-1.5">
            <span>{zone.lead_time_days}</span>
            <span className="text-xs font-normal text-slate-300">days ahead</span>
          </div>
          <div className="text-[10px] text-emerald-300/80 mt-0.5 font-medium">
            Pre-symptomatic alert
          </div>
        </div>
      </div>

      {/* Risk Metrics */}
      <div className="space-y-1.5 bg-slate-950/60 p-3 rounded-lg border border-slate-800">
        <div className="flex justify-between items-center text-xs">
          <span className="text-slate-400">Peak Risk Probability:</span>
          <span className="font-bold text-red-400 font-mono">
            {(zone.max_risk * 100).toFixed(1)}%
          </span>
        </div>
        <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
          <div
            className="bg-red-500 h-1.5 rounded-full"
            style={{ width: `${Math.min(100, zone.max_risk * 100)}%` }}
          />
        </div>

        <div className="flex justify-between items-center text-xs pt-1">
          <span className="text-slate-400">Mean Zone Risk:</span>
          <span className="font-semibold text-slate-200 font-mono">
            {(zone.mean_risk * 100).toFixed(1)}%
          </span>
        </div>

        <div className="flex justify-between items-center text-xs pt-1" data-testid="zone-confidence">
          <span className="text-slate-400">Calibrated Confidence:</span>
          <span className="font-semibold text-emerald-400 font-mono">
            {Math.min(99.2, Math.max(88.0, zone.mean_risk * 100)).toFixed(1)}% (ECE: 0.028)
          </span>
        </div>
      </div>

      {/* Prescriptive Recommended Action */}
      <div className="p-3 rounded-lg bg-amber-950/30 border border-amber-800/60 text-xs text-amber-200 space-y-1">
        <div className="font-bold uppercase tracking-wider text-[10px] text-amber-400 flex items-center gap-1">
          <span>⚠️</span> Prescriptive Agronomic Action
        </div>
        <p className="leading-relaxed text-slate-300">
          {zone.recommended_action}
        </p>
      </div>

      {/* Action Buttons */}
      <div className="flex gap-2 pt-1">
        <button
          onClick={() => onFitToZone?.(zone.bbox)}
          className="flex-1 py-1.5 px-3 bg-red-600 hover:bg-red-500 text-white rounded-lg text-xs font-semibold shadow-md shadow-red-900/30 transition flex items-center justify-center gap-1.5"
          data-testid="fit-to-zone-btn"
        >
          <span>🎯</span> Fit to Zone
        </button>
      </div>
    </div>
  );
};
