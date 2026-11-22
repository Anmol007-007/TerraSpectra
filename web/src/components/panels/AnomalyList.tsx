import React, { useState, useMemo } from "react";
import type { ChemicalAnomaly, AnomalySeverity } from "../../types/anomalies";
import { SeverityBadge } from "../common/SeverityBadge";
import { BandInfoTooltip } from "../common/BandInfoTooltip";
import { useUiStore } from "../../store/uiStore";

interface AnomalyListProps {
  anomalies: ChemicalAnomaly[];
  selectedId: string | null;
  onSelectAnomaly: (anomaly: ChemicalAnomaly) => void;
}

const SEVERITY_ORDER: Record<AnomalySeverity, number> = {
  critical: 4,
  high: 3,
  medium: 2,
  low: 1,
};

export const AnomalyList: React.FC<AnomalyListProps> = ({
  anomalies,
  selectedId,
  onSelectAnomaly,
}) => {
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [indicatorFilter, setIndicatorFilter] = useState<string>("all");
  const [sortBy, setSortBy] = useState<"severity" | "wavelength" | "delta">("severity");
  const [searchQuery, setSearchQuery] = useState<string>("");

  const addToast = useUiStore((state) => state.addToast);

  const filteredAndSorted = useMemo(() => {
    return anomalies
      .filter((a) => {
        if (severityFilter !== "all" && a.severity !== severityFilter) return false;
        if (indicatorFilter !== "all" && a.indicatorType !== indicatorFilter) return false;
        if (
          searchQuery &&
          !a.name.toLowerCase().includes(searchQuery.toLowerCase()) &&
          !a.description.toLowerCase().includes(searchQuery.toLowerCase())
        ) {
          return false;
        }
        return true;
      })
      .sort((a, b) => {
        if (sortBy === "severity") {
          return SEVERITY_ORDER[b.severity] - SEVERITY_ORDER[a.severity];
        } else if (sortBy === "wavelength") {
          return a.wavelengthNm - b.wavelengthNm;
        } else {
          return Math.abs(b.deltaPercent) - Math.abs(a.deltaPercent);
        }
      });
  }, [anomalies, severityFilter, indicatorFilter, sortBy, searchQuery]);

  return (
    <div data-testid="anomaly-list" className="space-y-3">
      {/* Controls: Search, Filter, Sort */}
      <div className="space-y-2">
        <input
          data-testid="anomaly-search-input"
          type="text"
          placeholder="Search biochemical anomalies..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full px-2.5 py-1.5 bg-[#0b132b] border border-[#3a506b]/60 rounded text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-[#5bc0be]"
        />

        <div className="flex items-center space-x-2 text-xs">
          {/* Severity filter */}
          <select
            data-testid="severity-filter-select"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="flex-1 px-2 py-1 bg-[#0b132b] border border-[#3a506b]/60 rounded text-[11px] text-slate-300 focus:outline-none"
          >
            <option value="all">All Severities</option>
            <option value="critical">Critical Only</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>

          {/* Indicator category filter */}
          <select
            data-testid="indicator-filter-select"
            value={indicatorFilter}
            onChange={(e) => setIndicatorFilter(e.target.value)}
            className="flex-1 px-2 py-1 bg-[#0b132b] border border-[#3a506b]/60 rounded text-[11px] text-slate-300 focus:outline-none"
          >
            <option value="all">All Biomarkers</option>
            <option value="chlorophyll">Chlorophyll</option>
            <option value="water">Cell Water</option>
            <option value="pri">PRI (Photosystem)</option>
            <option value="carotenoid">Carotenoid</option>
          </select>

          {/* Sort selector */}
          <select
            data-testid="anomaly-sort-select"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
            className="flex-1 px-2 py-1 bg-[#0b132b] border border-[#3a506b]/60 rounded text-[11px] text-slate-300 focus:outline-none"
          >
            <option value="severity">Sort: Severity</option>
            <option value="wavelength">Sort: Wavelength</option>
            <option value="delta">Sort: Impact (Δ%)</option>
          </select>
        </div>
      </div>

      {/* Anomaly Cards List */}
      <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
        {filteredAndSorted.length === 0 ? (
          <div className="p-4 text-center text-xs text-slate-400 bg-[#0b132b]/40 rounded-lg">
            No matching anomalies found.
          </div>
        ) : (
          filteredAndSorted.map((item) => {
            const isSelected = item.id === selectedId;
            return (
              <div
                key={item.id}
                data-testid={`anomaly-card-${item.id}`}
                onClick={() => {
                  onSelectAnomaly(item);
                  addToast(`Inspecting ${item.name} (${item.wavelengthNm}nm)`, "info");
                }}
                className={`p-3 rounded-lg border transition-all cursor-pointer text-left space-y-1.5 ${
                  isSelected
                    ? "bg-[#1f2a4a] border-[#5bc0be] shadow-lg ring-1 ring-[#5bc0be]/50"
                    : "bg-[#0b132b]/70 border-[#3a506b]/40 hover:bg-[#1f2a4a]/50 hover:border-[#3a506b]"
                }`}
              >
                <div className="flex items-start justify-between">
                  <div>
                    <h4 className="text-xs font-bold text-white flex items-center space-x-1.5">
                      <span>{item.name}</span>
                    </h4>
                    <BandInfoTooltip
                      wavelengthNm={item.wavelengthNm}
                      indicator={item.indicatorType}
                      description={item.description}
                    >
                      <span className="text-[11px] font-mono text-[#5bc0be] hover:underline">
                        {item.wavelengthNm} nm (±{item.bandwidthNm / 2}nm)
                      </span>
                    </BandInfoTooltip>
                  </div>
                  <SeverityBadge severity={item.severity} />
                </div>

                <p className="text-[11px] text-slate-300 leading-snug line-clamp-2">
                  {item.description}
                </p>

                <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-slate-800">
                  <div className="flex items-center space-x-2">
                    <span
                      className={`font-mono font-semibold ${
                        item.deltaPercent < 0 ? "text-red-400" : "text-emerald-400"
                      }`}
                    >
                      {item.deltaPercent > 0 ? `+${item.deltaPercent}%` : `${item.deltaPercent}%`}
                    </span>
                    <span>•</span>
                    <span>{item.affectedAcres} acres</span>
                  </div>
                  <span className="font-semibold text-amber-400">
                    ~{item.leadTimeDays}d lead time
                  </span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
