import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { AcreageAtRiskChart } from "../components/charts/AcreageAtRiskChart";
import { RiskThresholdSlider } from "../components/common/RiskThresholdSlider";
import type { AcreageBreakdown, StateAcreageItem } from "../types/analytics";

// Mock recharts
vi.mock("recharts", async () => {
  const original = await vi.importActual<Record<string, unknown>>("recharts");
  return {
    ...original,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 400, height: 200 }}>{children}</div>
    ),
  };
});

const mockBreakdown: AcreageBreakdown = {
  totalAcres: 1000.0,
  healthyAcres: 920.0,
  stressedAcres: 74.8,
  diseasedAcres: 5.2,
  healthyPct: 92.0,
  stressedPct: 7.5,
  diseasedPct: 0.5,
};

const mockDistribution: StateAcreageItem[] = [
  { state: "healthy", label: "Healthy Crop", acres: 920.0, percentage: 92.0, color: "#10b981" },
  { state: "stressed", label: "Pre-Symptomatic Stress (~21d)", acres: 74.8, percentage: 7.5, color: "#f59e0b" },
  { state: "diseased", label: "Visible Blight", acres: 5.2, percentage: 0.5, color: "#ef4444" },
];

describe("AcreageAtRiskChart", () => {
  it("renders acreage chart header, total acres, and legend", () => {
    render(
      <AcreageAtRiskChart
        data={mockDistribution}
        breakdown={mockBreakdown}
        farmId="farm_001"
      />
    );

    expect(screen.getByText(/Acreage at Risk/i)).toBeInTheDocument();
    expect(screen.getByText(/Total: 1000 ac/i)).toBeInTheDocument();
    expect(screen.getByTestId("chart-legend")).toBeInTheDocument();
    expect(screen.getByText(/Healthy Crop/i)).toBeInTheDocument();
  });

  it("toggles between bar and donut chart variants", () => {
    render(
      <AcreageAtRiskChart
        data={mockDistribution}
        breakdown={mockBreakdown}
      />
    );

    const barToggle = screen.getByTestId("toggle-bar-view");
    const donutToggle = screen.getByTestId("toggle-donut-view");

    expect(barToggle).toHaveClass("bg-[#5bc0be]");

    fireEvent.click(donutToggle);
    expect(donutToggle).toHaveClass("bg-[#5bc0be]");

    fireEvent.click(barToggle);
    expect(barToggle).toHaveClass("bg-[#5bc0be]");
  });

  it("handles CSV export click", () => {
    const onExport = vi.fn();
    render(
      <AcreageAtRiskChart
        data={mockDistribution}
        breakdown={mockBreakdown}
        onExportCsv={onExport}
      />
    );

    const exportBtn = screen.getByTestId("export-csv-btn");
    fireEvent.click(exportBtn);
    expect(onExport).toHaveBeenCalledTimes(1);
  });
});

describe("RiskThresholdSlider", () => {
  it("adjusts threshold and fires onChange callback", () => {
    const onChange = vi.fn();
    render(<RiskThresholdSlider threshold={0.5} onChange={onChange} />);

    expect(screen.getByText("0.50")).toBeInTheDocument();

    const slider = screen.getByRole("slider");
    fireEvent.change(slider, { target: { value: "0.35" } });
    expect(onChange).toHaveBeenCalledWith(0.35);

    // Preset button
    const presetBtn = screen.getByRole("button", { name: /action confirmed/i });
    fireEvent.click(presetBtn);
    expect(onChange).toHaveBeenCalledWith(0.70);
  });
});
