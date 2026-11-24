import React from "react";
import { useUiStore } from "../../store/uiStore";
import { exportAnalyticsToCsv, exportMapToPng } from "../../utils/exportUtils";
import type { AnalyticsSummaryData } from "../../types/analytics";
import type { RiskZoneCollection } from "../../types/zones";
import mockZonesData from "../../api/mocks/risk_zones.json";

interface AnalyticsSummaryHeaderProps {
  data: AnalyticsSummaryData;
}

export const AnalyticsSummaryHeader: React.FC<AnalyticsSummaryHeaderProps> = ({ data }) => {
  const {
    theme,
    toggleTheme,
    showUncertainty,
    toggleUncertainty,
    addToast,
  } = useUiStore();

  const handleExportCsv = () => {
    try {
      const zoneCollection = mockZonesData as unknown as RiskZoneCollection;
      exportAnalyticsToCsv(data, zoneCollection.features);
      addToast("Analytics summary CSV exported successfully", "success");
    } catch {
      addToast("Failed to export analytics CSV", "error");
    }
  };

  const handleExportPng = () => {
    try {
      exportMapToPng();
      addToast("Map snapshot PNG exported", "success");
    } catch {
      addToast("Failed to export map image", "error");
    }
  };

  return (
    <div
      className="flex flex-col space-y-2 border-b border-[#3a506b]/40 pb-3"
      data-testid="analytics-summary-header"
    >
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-white flex items-center space-x-1.5">
            <span>Crop Health Analytics</span>
            <span className="text-[10px] font-semibold uppercase px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/40">
              v0.2.0
            </span>
          </h3>
          <p className="text-[11px] text-slate-400 mt-0.5">
            Parcel: <span className="text-[#5bc0be] font-medium">{data.farmId}</span> (1,000 Acres)
          </p>
        </div>

        {/* Lead time badge */}
        <span
          className="text-[10px] font-semibold uppercase px-2 py-0.5 rounded bg-[#5bc0be]/20 text-[#5bc0be] border border-[#5bc0be]/40"
          data-testid="lead-time-badge"
        >
          {data.forecastHorizonDays}d Lead Time
        </span>
      </div>

      {/* Action Toolbar */}
      <div className="flex items-center justify-between gap-2 pt-1 text-xs">
        {/* Uncertainty Overlay Toggle */}
        <button
          onClick={toggleUncertainty}
          className={`flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium border transition ${
            showUncertainty
              ? "bg-purple-950/60 border-purple-500 text-purple-300"
              : "bg-slate-800/80 border-slate-700 text-slate-300 hover:bg-slate-700"
          }`}
          data-testid="toggle-uncertainty-btn"
          aria-label="Toggle uncertainty overlay"
        >
          <span className="text-purple-400">🔮</span>
          <span>Uncertainty {showUncertainty ? "ON" : "OFF"}</span>
        </button>

        <div className="flex items-center gap-1.5">
          {/* Export CSV */}
          <button
            onClick={handleExportCsv}
            className="flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition"
            data-testid="export-analytics-csv"
            title="Export summary data as CSV"
          >
            <span>📥</span>
            <span>CSV</span>
          </button>

          {/* Export PNG */}
          <button
            onClick={handleExportPng}
            className="flex items-center gap-1 px-2 py-1 rounded text-[11px] font-medium bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition"
            data-testid="export-map-png"
            title="Export map view as PNG"
          >
            <span>📷</span>
            <span>PNG</span>
          </button>

          {/* Theme Toggle */}
          <button
            onClick={toggleTheme}
            className="px-2 py-1 rounded text-[11px] font-medium bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition"
            data-testid="theme-toggle"
            aria-label="Toggle dark/light theme"
            title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          >
            {theme === "dark" ? "🌙" : "☀️"}
          </button>
        </div>
      </div>
    </div>
  );
};
