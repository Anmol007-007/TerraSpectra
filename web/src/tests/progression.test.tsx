import React from "react";
import { describe, it, expect, beforeEach, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SpectralHealthChart } from "../components/timeline/SpectralHealthChart";
import { ProgressionStatsCard } from "../components/timeline/ProgressionStatsCard";
import { CompareOverlay } from "../components/timeline/CompareOverlay";
import { TimelineSlider } from "../components/timeline/TimelineSlider";
import {
  clearFrameCache,
  computeProgressionSummary,
  getCachedFrame,
  toSpectralHealthPoint,
} from "../hooks/useSpectralHealth";
import { useUiStore } from "../store/uiStore";
import type { SpectralHealthPoint, SpectralHealthSeries } from "../types/timeline";

const SAMPLE_POINTS: SpectralHealthPoint[] = [
  toSpectralHealthPoint({
    date: "2026-04-27",
    scene_id: "farm_001",
    mean_health: 0.94,
    mean_ndvi: 0.78,
    mean_risk: 0.08,
    acres_at_risk: 0.4,
    cloud_cover: 0.02,
  }),
  toSpectralHealthPoint({
    date: "2026-05-11",
    scene_id: "farm_001",
    mean_health: 0.86,
    mean_ndvi: 0.7,
    mean_risk: 0.24,
    acres_at_risk: 1.8,
    cloud_cover: 0.01,
  }),
  toSpectralHealthPoint({
    date: "2026-06-01",
    scene_id: "farm_001",
    mean_health: 0.64,
    mean_ndvi: 0.51,
    mean_risk: 0.82,
    acres_at_risk: 5.1,
    cloud_cover: 0.01,
  }),
];

const SAMPLE_SERIES: SpectralHealthSeries = {
  scene_id: "farm_001",
  farm_id: "farm_001",
  points: SAMPLE_POINTS,
  ...computeProgressionSummary(SAMPLE_POINTS),
};

function renderWithQuery(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
}

describe("Spectral Health Progression & Compare Mode", () => {
  beforeEach(() => {
    clearFrameCache();
    useUiStore.setState({
      selectedSceneId: "farm_001",
      selectedDate: "2026-06-01",
      compareMode: "off",
      compareDate: "2026-04-27",
      swipePosition: 50,
    });
  });

  it("renders SpectralHealthChart and syncs scrubber click with selectedDate", () => {
    const onSelect = vi.fn();
    render(
      <SpectralHealthChart
        points={SAMPLE_POINTS}
        selectedDate="2026-06-01"
        onSelectDate={onSelect}
      />
    );
    expect(screen.getByTestId("spectral-health-chart")).toBeInTheDocument();
    expect(screen.getByTestId("chart-scrubber-line")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("chart-point-2026-05-11"));
    expect(onSelect).toHaveBeenCalledWith("2026-05-11");
  });

  it("renders ProgressionStatsCard with declining trend arrow and deltas", () => {
    render(<ProgressionStatsCard series={SAMPLE_SERIES} />);
    expect(screen.getByTestId("progression-stats-card")).toBeInTheDocument();
    expect(screen.getByTestId("trend-arrow-badge")).toHaveTextContent("Declining");
    expect(screen.getByTestId("progression-health-delta")).toHaveTextContent("-30.0%");
    expect(screen.getByTestId("progression-peak-risk")).toHaveTextContent("82%");
    expect(screen.getByTestId("progression-acres-delta")).toHaveTextContent("+4.7 ac");
  });

  it("toggles loop playback, compare mode, and progression drawer in TimelineSlider", () => {
    renderWithQuery(<TimelineSlider pointsOverride={SAMPLE_POINTS} isLoadingOverride={false} />);

    const loopBtn = screen.getByTestId("timeline-loop-toggle");
    expect(loopBtn).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(loopBtn);
    expect(loopBtn).toHaveAttribute("aria-pressed", "false");

    const compareBtn = screen.getByTestId("timeline-compare-toggle");
    expect(useUiStore.getState().compareMode).toBe("off");
    fireEvent.click(compareBtn);
    expect(useUiStore.getState().compareMode).toBe("side-by-side");
    fireEvent.click(compareBtn);
    expect(useUiStore.getState().compareMode).toBe("swipe");

    const chartToggle = screen.getByTestId("timeline-chart-toggle");
    fireEvent.click(chartToggle);
    expect(screen.getByTestId("progression-drawer")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("chart-point-2026-04-27"));
    expect(useUiStore.getState().selectedDate).toBe("2026-04-27");
  });

  it("renders CompareOverlay in side-by-side and swipe modes", () => {
    const onSwipe = vi.fn();
    const onClose = vi.fn();

    const { rerender } = render(
      <CompareOverlay
        mode="side-by-side"
        beforePoint={SAMPLE_POINTS[0]}
        afterPoint={SAMPLE_POINTS[2]}
        swipePosition={50}
        onSwipeChange={onSwipe}
        onClose={onClose}
      />
    );
    expect(screen.getByTestId("compare-side-by-side")).toBeInTheDocument();

    rerender(
      <CompareOverlay
        mode="swipe"
        beforePoint={SAMPLE_POINTS[0]}
        afterPoint={SAMPLE_POINTS[2]}
        swipePosition={50}
        onSwipeChange={onSwipe}
        onClose={onClose}
      />
    );
    expect(screen.getByTestId("compare-swipe-view")).toBeInTheDocument();
    const slider = screen.getByTestId("compare-swipe-slider");
    fireEvent.change(slider, { target: { value: "72" } });
    expect(onSwipe).toHaveBeenCalledWith(72);
  });

  it("returns undefined for uncached frames before population", () => {
    expect(getCachedFrame("farm_001", "2026-04-27")).toBeUndefined();
  });
});
