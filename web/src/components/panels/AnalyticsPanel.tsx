import React, { useMemo, useState } from "react";
import { useAnalytics } from "../../hooks/useAnalytics";
import { useUiStore } from "../../store/uiStore";
import { useKeyboardShortcuts } from "../../hooks/useKeyboardShortcuts";
import { Tabs } from "../common/Tabs";
import { AcreageAtRiskChart } from "../charts/AcreageAtRiskChart";
import { RiskThresholdSlider } from "../common/RiskThresholdSlider";
import { EmptyState } from "../common/EmptyState";
import { AnalyticsSummaryHeader } from "./AnalyticsSummaryHeader";
import { KPISummary } from "./KPISummary";
import { InferenceControls } from "./InferenceControls";
import type { ChemicalAnomaly } from "../../types/anomalies";
import mockAnomaliesData from "../../api/mocks/anomalies.json";
import { AnomalyList } from "./AnomalyList";
import { ZoneList } from "./ZoneList";
import { AnomalyChart } from "../charts/AnomalyChart";
import { WavelengthBarChart } from "../charts/WavelengthBarChart";
import { ChlorophyllIndicator } from "../indicators/ChlorophyllIndicator";
import { WaterStressIndicator } from "../indicators/WaterStressIndicator";
import { PriIndicator } from "../indicators/PriIndicator";
import { AnomaliesLegend } from "../common/AnomaliesLegend";

export interface AnalyticsPanelProps {
  sceneId?: string;
  onRefresh?: () => void;
}

export const AnalyticsPanel: React.FC<AnalyticsPanelProps> = ({
  sceneId = "farm_001",
  onRefresh,
}) => {
  // Global keyboard shortcuts (1, 2, 3, u, t, Escape)
  useKeyboardShortcuts();

  const { data, isLoading, isError, refetch } = useAnalytics(sceneId);
  const {
    riskThreshold,
    setRiskThreshold,
    selectedAnomalyId,
    setSelectedAnomalyId,
    selectedZoneId,
    setSelectedZoneId,
    activeTab,
    setActiveTab,
  } = useUiStore();
  const [selectedAnomaly, setSelectedAnomaly] = useState<ChemicalAnomaly | null>(null);

  const anomaliesList: ChemicalAnomaly[] = useMemo(
    () => mockAnomaliesData as unknown as ChemicalAnomaly[],
    []
  );
  const activeAnomaly = useMemo(
    () => selectedAnomaly || anomaliesList.find((a) => a.id === selectedAnomalyId) || anomaliesList[0],
    [selectedAnomaly, anomaliesList, selectedAnomalyId]
  );

  const tabs = useMemo(
    () => [
      { id: "overview", label: "Overview" },
      { id: "zones", label: "Risk Zones" },
      { id: "acreage", label: "Acreage" },
      { id: "anomalies", label: "Spectral", count: data.anomalies.length },
    ],
    [data.anomalies.length]
  );

  const handleRefresh = () => {
    void refetch();
    if (onRefresh) onRefresh();
  };

  if (isError) {
    return (
      <div className="p-4" data-testid="analytics-error">
        <EmptyState
          title="Failed to Load Analytics"
          message="Could not retrieve farm analytics data. Please check connection and try again."
          actionLabel="Retry"
          onAction={handleRefresh}
        />
      </div>
    );
  }

  return (
    <div
      className="p-4 flex flex-col space-y-4 text-slate-100 h-full overflow-y-auto"
      data-testid="analytics-panel"
    >
      {/* Analytics Summary Header with Actions & Toggles */}
      <AnalyticsSummaryHeader data={data} />

      {/* Live API Scene/Model Selector & Run Prediction Controls */}
      <InferenceControls />

      {/* KPI Cards Grid */}
      <KPISummary data={data} isLoading={isLoading} />

      {/* Hotspot Alert Banner */}
      {data.hotspot5AcreDetected && (
        <div
          className="p-3 bg-red-950/40 border border-red-500/50 rounded-lg flex items-start space-x-2 text-xs"
          data-testid="hotspot-alert-banner"
        >
          <span className="text-red-400 text-base leading-none">⚠️</span>
          <div>
            <span className="font-semibold text-red-200">5-Acre Blight Hotspot Detected</span>
            <p className="text-[11px] text-red-300/80 mt-0.5">
              Fungal blight forecasted ~21 days ahead of visible symptoms. Targeted fungicide
              spraying recommended for immediate intervention.
            </p>
          </div>
        </div>
      )}

      {/* Interactive Risk Sensitivity Threshold Slider */}
      <RiskThresholdSlider
        threshold={riskThreshold}
        onChange={setRiskThreshold}
      />

      {/* Tabs */}
      <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {/* Tab Content */}
      {activeTab === "overview" && (
        <div className="space-y-4" data-testid="tab-overview">
          <AcreageAtRiskChart
            data={data.distribution}
            breakdown={data.breakdown}
            farmId={data.farmId}
          />
        </div>
      )}

      {activeTab === "acreage" && (
        <div className="space-y-3" data-testid="tab-acreage">
          <div className="bg-[#1f2a4a]/40 rounded-lg border border-[#3a506b]/40 overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-[#141d36] text-slate-400 border-b border-[#3a506b]/40">
                <tr>
                  <th className="text-left p-2">Status</th>
                  <th className="text-right p-2">Acres</th>
                  <th className="text-right p-2">Share</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#3a506b]/20">
                {data.distribution.map((item) => (
                  <tr key={item.state} className="hover:bg-[#1f2a4a]/60">
                    <td className="p-2 flex items-center space-x-2">
                      <span
                        className="w-2.5 h-2.5 rounded-full shrink-0"
                        style={{ backgroundColor: item.color }}
                      />
                      <span className="text-slate-200">{item.label}</span>
                    </td>
                    <td className="p-2 text-right font-mono text-white font-semibold">
                      {item.acres}
                    </td>
                    <td className="p-2 text-right font-mono text-[#5bc0be]">
                      {item.percentage}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === "zones" && (
        <div className="space-y-4" data-testid="tab-zones">
          <ZoneList
            selectedZoneId={selectedZoneId}
            onSelectZone={setSelectedZoneId}
          />
        </div>
      )}

      {activeTab === "anomalies" && (
        <div className="space-y-4" data-testid="tab-anomalies">
          {/* Physiological Biomarker Indicators */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
            <ChlorophyllIndicator value={activeAnomaly?.indicatorType === "chlorophyll" ? activeAnomaly.deltaPercent : -25.0} />
            <WaterStressIndicator value={activeAnomaly?.indicatorType === "water" ? activeAnomaly.deltaPercent : -18.2} />
            <PriIndicator value={activeAnomaly?.indicatorType === "pri" ? activeAnomaly.deltaPercent : -16.7} />
          </div>

          {/* Interactive Spectral Reflectance Continuum Chart */}
          <AnomalyChart anomaly={activeAnomaly} />

          {/* Wavelength Bar Chart */}
          <WavelengthBarChart
            anomalies={anomaliesList}
            selectedId={activeAnomaly?.id || null}
            onSelect={(id) => {
              const found = anomaliesList.find((a) => a.id === id) || null;
              setSelectedAnomaly(found);
              setSelectedAnomalyId(id);
            }}
          />

          {/* Anomalies List with Filters and Tooltips */}
          <AnomalyList
            anomalies={anomaliesList}
            selectedId={activeAnomaly?.id || null}
            onSelectAnomaly={(anom) => {
              setSelectedAnomaly(anom);
              setSelectedAnomalyId(anom.id);
            }}
          />

          {/* Biochemical Anomalies Legend */}
          <AnomaliesLegend />
        </div>
      )}
    </div>
  );
};
