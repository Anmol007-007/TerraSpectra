/**
 * List and filter panel for detected geospatial blight risk zones.
 */

import React, { useMemo, useState } from "react";
import type { RiskZoneCollection, RiskZoneFeature } from "../../types/zones";
import mockZonesData from "../../api/mocks/risk_zones.json";
import { SeverityBadge } from "../common/SeverityBadge";
import { ZoneDetails } from "./ZoneDetails";

const MOCK_ZONES = mockZonesData as unknown as RiskZoneCollection;

interface ZoneListProps {
  selectedZoneId: string | null;
  onSelectZone: (zoneId: string | null) => void;
  onFitToZone?: (bbox: [number, number, number, number]) => void;
  zones?: RiskZoneFeature[];
}

export const ZoneList: React.FC<ZoneListProps> = ({
  selectedZoneId,
  onSelectZone,
  onFitToZone,
  zones = MOCK_ZONES.features,
}) => {
  const [minRisk, setMinRisk] = useState<number>(0.50);
  const [search, setSearch] = useState<string>("");

  const filteredZones = useMemo(() => {
    return zones.filter((f) => {
      const p = f.properties;
      const matchesRisk = p.max_risk >= minRisk;
      const matchesSearch =
        search === "" ||
        p.label.toLowerCase().includes(search.toLowerCase()) ||
        p.id.toLowerCase().includes(search.toLowerCase()) ||
        p.severity.toLowerCase().includes(search.toLowerCase());
      return matchesRisk && matchesSearch;
    });
  }, [zones, minRisk, search]);

  const activeZoneFeature = useMemo(() => {
    return zones.find((f) => f.properties.id === selectedZoneId);
  }, [zones, selectedZoneId]);

  return (
    <div className="space-y-4" data-testid="zone-list-panel">
      {/* Search and Filters */}
      <div className="space-y-2.5 bg-slate-900/60 p-3 rounded-xl border border-slate-800">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-300">Min Risk Filter</span>
          <span className="text-xs font-mono font-bold text-red-400">
            {(minRisk * 100).toFixed(0)}%
          </span>
        </div>
        <input
          type="range"
          min="0.50"
          max="0.95"
          step="0.05"
          value={minRisk}
          onChange={(e) => setMinRisk(parseFloat(e.target.value))}
          className="w-full accent-red-500 h-1.5 bg-slate-700 rounded-lg cursor-pointer"
          data-testid="min-risk-slider"
        />

        <input
          type="text"
          placeholder="Search zones by ID or label..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full px-2.5 py-1.5 bg-slate-950 border border-slate-700 rounded-lg text-xs text-white placeholder-slate-500 focus:outline-none focus:border-red-500"
          data-testid="zone-search-input"
        />
      </div>

      {/* Selected Zone Details Card (if selected) */}
      {activeZoneFeature && (
        <ZoneDetails
          zone={activeZoneFeature.properties}
          onFitToZone={onFitToZone}
          onDeselect={() => onSelectZone(null)}
        />
      )}

      {/* Zones Cards List */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs text-slate-400 px-1">
          <span>Detected Zones ({filteredZones.length})</span>
          <span>Click to inspect & fit</span>
        </div>

        {filteredZones.length === 0 ? (
          <div className="p-4 text-center text-xs text-slate-500 border border-slate-800 rounded-lg">
            No zones match filter threshold (≥{(minRisk * 100).toFixed(0)}%)
          </div>
        ) : (
          filteredZones.map((f) => {
            const p = f.properties;
            const isSelected = p.id === selectedZoneId;
            const is5AcreHotspot = p.area_acres >= 4.5 && p.area_acres <= 5.5;

            return (
              <div
                key={p.id}
                onClick={() => {
                  onSelectZone(isSelected ? null : p.id);
                  if (!isSelected && onFitToZone) {
                    onFitToZone(p.bbox);
                  }
                }}
                className={`p-3 rounded-xl border transition-all cursor-pointer ${
                  isSelected
                    ? "bg-slate-800/95 border-red-500 shadow-md shadow-red-900/30 ring-1 ring-red-500"
                    : is5AcreHotspot
                    ? "bg-red-950/20 hover:bg-red-950/40 border-red-800/60"
                    : "bg-slate-900/50 hover:bg-slate-800/70 border-slate-800"
                }`}
                data-testid={`zone-card-${p.id}`}
              >
                <div className="flex items-start justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-white">{p.label}</span>
                      <SeverityBadge severity={p.severity} />
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      <span className="font-bold text-slate-200">{p.area_acres} acres</span> · {p.pixel_count} pixels
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs font-mono font-bold text-red-400">
                      {(p.max_risk * 100).toFixed(0)}% risk
                    </div>
                    <div className="text-[10px] text-emerald-400 font-medium">
                      {p.lead_time_days}d lead
                    </div>
                  </div>
                </div>

                <div className="mt-2 text-[11px] text-slate-300 line-clamp-1 italic">
                  {p.recommended_action}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
