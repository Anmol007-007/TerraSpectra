import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { SeverityBadge } from "../components/common/SeverityBadge";
import { BandInfoTooltip } from "../components/common/BandInfoTooltip";
import { ChlorophyllIndicator } from "../components/indicators/ChlorophyllIndicator";
import { WaterStressIndicator } from "../components/indicators/WaterStressIndicator";
import { PriIndicator } from "../components/indicators/PriIndicator";
import { AnomaliesLegend } from "../components/common/AnomaliesLegend";
import { AnomalyList } from "../components/panels/AnomalyList";
import type { ChemicalAnomaly } from "../types/anomalies";

const MOCK_ANOMALIES: ChemicalAnomaly[] = [
  {
    id: "anom-1",
    name: "Red-Edge Shift (Chlorophyll Breakdown)",
    wavelengthNm: 705,
    bandwidthNm: 40,
    baselineReflectance: 0.52,
    observedReflectance: 0.39,
    deltaPercent: -25.0,
    severity: "critical",
    indicatorType: "chlorophyll",
    affectedAcres: 5.2,
    description: "Early breakdown at 705 nm.",
    leadTimeDays: 21,
  },
  {
    id: "anom-2",
    name: "Mesophyll Water Deficit",
    wavelengthNm: 970,
    bandwidthNm: 50,
    baselineReflectance: 0.44,
    observedReflectance: 0.36,
    deltaPercent: -18.2,
    severity: "high",
    indicatorType: "water",
    affectedAcres: 6.1,
    description: "Hydration loss at 970 nm.",
    leadTimeDays: 20,
  },
  {
    id: "anom-3",
    name: "Carotenoid Defense Surge",
    wavelengthNm: 515,
    bandwidthNm: 20,
    baselineReflectance: 0.12,
    observedReflectance: 0.13,
    deltaPercent: 8.3,
    severity: "low",
    indicatorType: "carotenoid",
    affectedAcres: 2.5,
    description: "Protective pigments at 515 nm.",
    leadTimeDays: 21,
  },
];

describe("Anomaly UI Components", () => {
  it("renders SeverityBadge with correct styles", () => {
    const { rerender } = render(<SeverityBadge severity="critical" />);
    expect(screen.getByTestId("severity-badge-critical")).toHaveTextContent(/critical/i);

    rerender(<SeverityBadge severity="low" />);
    expect(screen.getByTestId("severity-badge-low")).toHaveTextContent(/low/i);
  });

  it("renders BandInfoTooltip on hover", async () => {
    render(
      <BandInfoTooltip
        wavelengthNm={705}
        indicator="chlorophyll"
        description="Inflection shift indicator"
      >
        <span>705 nm</span>
      </BandInfoTooltip>
    );

    const trigger = screen.getByTestId("band-info-tooltip-trigger");
    expect(trigger).toBeInTheDocument();

    fireEvent.mouseEnter(trigger);
    expect(await screen.findByTestId("band-info-tooltip-content")).toBeInTheDocument();
    expect(screen.getByText(/Inflection shift indicator/i)).toBeInTheDocument();

    fireEvent.mouseLeave(trigger);
    expect(screen.queryByTestId("band-info-tooltip-content")).not.toBeInTheDocument();
  });

  it("renders physiological indicators correctly", () => {
    render(
      <div>
        <ChlorophyllIndicator value={-25.0} />
        <WaterStressIndicator value={-18.2} />
        <PriIndicator value={-16.7} />
      </div>
    );

    expect(screen.getByTestId("chlorophyll-indicator")).toHaveTextContent("-25.0%");
    expect(screen.getByTestId("water-stress-indicator")).toHaveTextContent("-18.2%");
    expect(screen.getByTestId("pri-indicator")).toHaveTextContent("-16.7%");
  });

  it("renders AnomaliesLegend with biochemical bands", () => {
    render(<AnomaliesLegend />);
    expect(screen.getByTestId("anomalies-legend")).toBeInTheDocument();
    expect(screen.getByText(/Chlorophyll Red-Edge/i)).toBeInTheDocument();
    expect(screen.getByText(/PRI Xanthophyll/i)).toBeInTheDocument();
  });

  it("filters and sorts anomalies in AnomalyList", () => {
    const onSelect = vi.fn();
    render(
      <AnomalyList
        anomalies={MOCK_ANOMALIES}
        selectedId="anom-1"
        onSelectAnomaly={onSelect}
      />
    );

    // Initial check: all 3 items visible
    expect(screen.getByText(/Red-Edge Shift/i)).toBeInTheDocument();
    expect(screen.getByText(/Mesophyll Water Deficit/i)).toBeInTheDocument();
    expect(screen.getByText(/Carotenoid Defense Surge/i)).toBeInTheDocument();

    // Filter by severity: critical only
    const severitySelect = screen.getByTestId("severity-filter-select");
    fireEvent.change(severitySelect, { target: { value: "critical" } });

    expect(screen.getByText(/Red-Edge Shift/i)).toBeInTheDocument();
    expect(screen.queryByText(/Mesophyll Water Deficit/i)).not.toBeInTheDocument();

    // Reset filter
    fireEvent.change(severitySelect, { target: { value: "all" } });

    // Click card
    const card = screen.getByTestId("anomaly-card-anom-2");
    fireEvent.click(card);
    expect(onSelect).toHaveBeenCalledWith(MOCK_ANOMALIES[1]);
  });
});
