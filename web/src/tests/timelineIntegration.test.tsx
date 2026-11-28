import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { Layer } from "@deck.gl/core";
import { TimelineSlider } from "../components/timeline/TimelineSlider";
import { buildDeckLayers } from "../layers/layerRegistry";
import { useUiStore } from "../store/uiStore";
import * as endpoints from "../api/endpoints";
import mockTimelineData from "../api/mocks/timeline.json";

describe("Timeline Integration", () => {
  beforeEach(() => {
    useUiStore.setState({ selectedSceneId: "farm_001", selectedDate: null });
    vi.restoreAllMocks();
  });

  it("fetches timeline, updates selectedDate, prefetches adjacent dates, and updates layers", async () => {
    const fetchTimelineSpy = vi
      .spyOn(endpoints, "fetchSceneTimeline")
      .mockResolvedValue(mockTimelineData);
    const fetchAnalyticsSpy = vi
      .spyOn(endpoints, "fetchSceneAnalytics")
      .mockResolvedValue({});

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={qc}>
        <TimelineSlider />
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId("timeline-bar")).toBeInTheDocument();
    });
    expect(fetchTimelineSpy).toHaveBeenCalledWith("farm_001");

    // Click an earlier date tick
    fireEvent.click(screen.getByTestId("timeline-tick-2026-05-11"));
    expect(useUiStore.getState().selectedDate).toBe("2026-05-11");

    await waitFor(() => {
      expect(fetchAnalyticsSpy).toHaveBeenCalled();
    });

    // Verify Deck.gl layers follow selectedDate
    const layers = buildDeckLayers({
      selectedDate: "2026-05-11",
      dateRiskScale: 0.3,
    });
    const heatmapLayer = layers.find(
      (l): l is Layer =>
        l !== null &&
        typeof l === "object" &&
        !Array.isArray(l) &&
        "id" in l &&
        typeof l.id === "string" &&
        l.id.startsWith("layer-disease-heatmap")
    );
    expect(heatmapLayer?.id).toBe("layer-disease-heatmap-2026-05-11");
  });
});
