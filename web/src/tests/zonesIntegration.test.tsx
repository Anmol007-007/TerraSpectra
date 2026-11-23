import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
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
      hotspot_acres: 4.67,
      cells: [],
    },
    isLoading: false,
    isError: false,
  }),
}));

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

describe("Risk Zones Integration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("navigates to Risk Zones tab, filters and selects a 5-acre hotspot", async () => {
    renderWithClient(<AnalyticsPanel sceneId="farm_001" />);

    // Click Risk Zones tab
    const zonesTab = screen.getByRole("tab", { name: /Risk Zones/i });
    expect(zonesTab).toBeInTheDocument();
    fireEvent.click(zonesTab);

    // Verify tab content rendered
    await waitFor(() => {
      expect(screen.getByTestId("tab-zones")).toBeInTheDocument();
    });

    expect(screen.getByTestId("zone-list-panel")).toBeInTheDocument();
    expect(screen.getByText(/Detected Zones/i)).toBeInTheDocument();

    // Find Primary 5-Acre Blight Hotspot card
    const hotspotCard = await screen.findByText(/Primary 5-Acre Blight Hotspot/i);
    expect(hotspotCard).toBeInTheDocument();

    // Click on hotspot card
    fireEvent.click(hotspotCard);

    // Verify ZoneDetails card appears with 21-day forecast info
    await waitFor(() => {
      expect(screen.getByTestId("zone-details-card")).toBeInTheDocument();
    });

    expect(screen.getAllByText(/days ahead/i).length).toBeGreaterThan(0);
    expect(screen.getByTestId("fit-to-zone-btn")).toBeInTheDocument();
  });
});
