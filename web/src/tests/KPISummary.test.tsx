import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { KPISummary } from "../components/panels/KPISummary";
import { AnalyticsSummaryHeader } from "../components/panels/AnalyticsSummaryHeader";
import { useUiStore } from "../store/uiStore";
import type { AnalyticsSummaryData } from "../types/analytics";

const mockAnalytics: AnalyticsSummaryData = {
  sceneId: "scene_001",
  farmId: "farm_001",
  timestamp: "2026-11-24T10:00:00Z",
  totalAcres: 1000.0,
  acresAtRisk: 4.67,
  meanRisk: 0.88,
  hotspot5AcreDetected: true,
  hotspotAcres: 4.67,
  meanUncertainty: 0.08,
  forecastHorizonDays: 21,
  breakdown: {
    totalAcres: 1000.0,
    healthyAcres: 995.33,
    stressedAcres: 4.67,
    diseasedAcres: 0.0,
    healthyPct: 99.53,
    stressedPct: 0.47,
    diseasedPct: 0.0,
  },
  distribution: [
    { state: "healthy", label: "Healthy", acres: 995.33, percentage: 99.53, color: "#10b981" },
    { state: "stressed", label: "Pre-Symptomatic", acres: 4.67, percentage: 0.47, color: "#f59e0b" },
    { state: "diseased", label: "Diseased", acres: 0.0, percentage: 0.0, color: "#ef4444" },
  ],
  anomalies: [],
};

describe("KPISummary and Polish Components", () => {
  beforeEach(() => {
    useUiStore.setState({
      theme: "dark",
      showUncertainty: false,
      activeTab: "overview",
      toasts: [],
    });
  });

  it("renders total farm acres KPI", () => {
    render(<KPISummary data={mockAnalytics} />);
    const totalEl = screen.getByTestId("total-acres-kpi");
    expect(totalEl).toBeDefined();
    expect(totalEl.textContent).toContain("1000");
    expect(totalEl.textContent).toContain("ac");
  });

  it("renders at-risk acres KPI and alert indicator", () => {
    render(<KPISummary data={mockAnalytics} />);
    const atRiskEl = screen.getByTestId("at-risk-acres-kpi");
    expect(atRiskEl).toBeDefined();
    expect(atRiskEl.textContent).toContain("4.67");
    expect(atRiskEl.textContent).toContain("Alert");
  });

  it("renders 7-day trend delta indicator", () => {
    render(<KPISummary data={mockAnalytics} />);
    const deltaEl = screen.getByTestId("trend-delta-indicator");
    expect(deltaEl).toBeDefined();
    expect(deltaEl.textContent).toContain("+0.42 ac");
    expect(deltaEl.textContent).toContain("+9.9%");
  });

  it("renders calibrated confidence KPI with ECE metric", () => {
    render(<KPISummary data={mockAnalytics} />);
    const confEl = screen.getByTestId("confidence-kpi");
    expect(confEl).toBeDefined();
    expect(confEl.textContent).toContain("94.2%");
    expect(confEl.textContent).toContain("ECE: 0.028");
  });

  it("toggles uncertainty overlay from summary header", () => {
    render(<AnalyticsSummaryHeader data={mockAnalytics} />);
    const toggleBtn = screen.getByTestId("toggle-uncertainty-btn");
    expect(toggleBtn.textContent).toContain("Uncertainty OFF");

    fireEvent.click(toggleBtn);
    expect(useUiStore.getState().showUncertainty).toBe(true);
    expect(toggleBtn.textContent).toContain("Uncertainty ON");
  });

  it("toggles dark and light mode theme", () => {
    render(<AnalyticsSummaryHeader data={mockAnalytics} />);
    const themeBtn = screen.getByTestId("theme-toggle");
    expect(useUiStore.getState().theme).toBe("dark");

    fireEvent.click(themeBtn);
    expect(useUiStore.getState().theme).toBe("light");
  });

  it("triggers CSV and PNG export handlers without crashing", () => {
    const createElementSpy = vi.spyOn(document, "createElement");
    render(<AnalyticsSummaryHeader data={mockAnalytics} />);

    const csvBtn = screen.getByTestId("export-analytics-csv");
    fireEvent.click(csvBtn);
    expect(createElementSpy).toHaveBeenCalledWith("a");

    const pngBtn = screen.getByTestId("export-map-png");
    fireEvent.click(pngBtn);
  });
});
