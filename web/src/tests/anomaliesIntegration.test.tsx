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

describe("Chemical Anomalies Panel End-to-End Integration", () => {
  it("navigates to Spectral tab, displays indicators, charts, and selects anomalies", async () => {
    renderWithClient(<AnalyticsPanel sceneId="farm_001" />);

    // 1. Switch to Spectral Tab
    const spectralTab = await screen.findByRole("tab", { name: /spectral/i });
    fireEvent.click(spectralTab);

    // 2. Verify Anomaly UI components are mounted
    expect(await screen.findByTestId("tab-anomalies")).toBeInTheDocument();
    expect(screen.getByTestId("chlorophyll-indicator")).toBeInTheDocument();
    expect(screen.getByTestId("water-stress-indicator")).toBeInTheDocument();
    expect(screen.getByTestId("pri-indicator")).toBeInTheDocument();
    expect(screen.getByTestId("anomaly-chart")).toBeInTheDocument();
    expect(screen.getByTestId("wavelength-bar-chart")).toBeInTheDocument();
    expect(screen.getByTestId("anomaly-list")).toBeInTheDocument();
    expect(screen.getByTestId("anomalies-legend")).toBeInTheDocument();

    // 3. Search and select an anomaly card
    const searchInput = screen.getByTestId("anomaly-search-input");
    fireEvent.change(searchInput, { target: { value: "Water" } });

    expect(screen.getByText(/Mesophyll Water Absorption Deficit/i)).toBeInTheDocument();
    expect(screen.queryByText(/Carotenoid Defense Surge/i)).not.toBeInTheDocument();

    // 4. Click anomaly card to select it
    const waterCard = screen.getByTestId("anomaly-card-anom-water-970");
    fireEvent.click(waterCard);
    expect(waterCard).toHaveClass("border-[#5bc0be]");
  });
});
