import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AnalyticsPanel } from "../components/panels/AnalyticsPanel";

vi.mock("../api/client", () => ({
  apiClient: vi.fn().mockImplementation(async () => {
    const mockData = await import("../api/mocks/analytics.json");
    return mockData.default;
  }),
}));

vi.mock("../hooks/usePrediction", () => ({
  usePrediction: () => ({
    data: {
      scene_id: "farm_001",
      farm_id: "GreenValley_1000Acres",
      timestamp: "2026-11-22T08:00:00Z",
      forecast_horizon_days: 21,
      hotspot_5acre_detected: true,
      hotspot_acres: 5.2,
      cells: [],
    },
    isLoading: false,
    isError: false,
  }),
}));

vi.mock("recharts", async () => {
  const original = await vi.importActual<Record<string, unknown>>("recharts");
  return {
    ...original,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 400, height: 200 }}>{children}</div>
    ),
  };
});

function renderWithClient(ui: React.ReactElement) {
  const testClient = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
      },
    },
  });
  return render(<QueryClientProvider client={testClient}>{ui}</QueryClientProvider>);
}

describe("Analytics Module End-to-End Integration", () => {
  it("integrates KPI metrics, risk threshold slider, and chart views", async () => {
    renderWithClient(<AnalyticsPanel sceneId="farm_001" />);

    // 1. Verify Farm Info and KPIs
    expect(await screen.findByText(/Crop Health Analytics/i)).toBeInTheDocument();
    expect(await screen.findByText(/1,000-acre baseline/i)).toBeInTheDocument();

    // 2. Adjust Risk Threshold Slider
    const slider = await screen.findByRole("slider");
    expect(slider).toBeInTheDocument();
    fireEvent.change(slider, { target: { value: "0.40" } });

    // 3. Verify Acreage at Risk Chart and View Toggles
    const donutToggle = await screen.findByTestId("toggle-donut-view");
    fireEvent.click(donutToggle);
    expect(donutToggle).toHaveClass("bg-[#5bc0be]");

    const barToggle = await screen.findByTestId("toggle-bar-view");
    fireEvent.click(barToggle);
    expect(barToggle).toHaveClass("bg-[#5bc0be]");

    // 4. Verify CSV Export Button
    const exportBtn = await screen.findByTestId("export-csv-btn");
    expect(exportBtn).toBeInTheDocument();
  });
});
