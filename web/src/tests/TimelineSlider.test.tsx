import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TimelineSlider } from "../components/timeline/TimelineSlider";
import { useUiStore } from "../store/uiStore";
import mockTimelineData from "../api/mocks/timeline.json";

function renderWithQuery(ui: React.ReactElement) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>);
}

describe("TimelineSlider", () => {
  beforeEach(() => {
    useUiStore.setState({ selectedSceneId: "farm_001", selectedDate: null });
  });

  it("renders loading skeleton when isLoadingOverride is true", () => {
    renderWithQuery(<TimelineSlider isLoadingOverride />);
    expect(screen.getByTestId("timeline-skeleton")).toBeInTheDocument();
  });

  it("renders date ticks, accessibility slider role, and readout", () => {
    renderWithQuery(<TimelineSlider pointsOverride={mockTimelineData.points} />);

    const slider = screen.getByRole("slider", { name: /acquisition date slider/i });
    expect(slider).toBeInTheDocument();
    expect(slider).toHaveAttribute("aria-valuemin", "0");
    expect(slider).toHaveAttribute("aria-valuemax", "5");

    for (const pt of mockTimelineData.points) {
      expect(screen.getByTestId(`timeline-tick-${pt.date}`)).toBeInTheDocument();
    }
    expect(screen.getByTestId("timeline-readout")).toBeInTheDocument();
  });

  it("handles play/pause toggle and speed cycling", () => {
    vi.useFakeTimers();
    renderWithQuery(<TimelineSlider pointsOverride={mockTimelineData.points} />);

    const playBtn = screen.getByTestId("timeline-play-pause");
    expect(playBtn).toHaveAttribute("aria-label", "Play timeline");
    fireEvent.click(playBtn);
    expect(playBtn).toHaveAttribute("aria-label", "Pause timeline");

    const speedBtn = screen.getByTestId("timeline-speed");
    expect(speedBtn).toHaveTextContent("1x");
    fireEvent.click(speedBtn);
    expect(speedBtn).toHaveTextContent("2x");
    fireEvent.click(speedBtn);
    expect(speedBtn).toHaveTextContent("4x");
    fireEvent.click(speedBtn);
    expect(speedBtn).toHaveTextContent("0.5x");

    vi.useRealTimers();
  });

  it("supports keyboard navigation and tick selection", () => {
    renderWithQuery(<TimelineSlider pointsOverride={mockTimelineData.points} />);

    const slider = screen.getByTestId("timeline-slider");
    fireEvent.keyDown(slider, { key: "Home" });
    expect(useUiStore.getState().selectedDate).toBe("2026-04-27");

    fireEvent.keyDown(slider, { key: "ArrowRight" });
    expect(useUiStore.getState().selectedDate).toBe("2026-05-04");

    fireEvent.keyDown(slider, { key: "End" });
    expect(useUiStore.getState().selectedDate).toBe("2026-06-01");

    fireEvent.click(screen.getByTestId("timeline-tick-2026-05-18"));
    expect(useUiStore.getState().selectedDate).toBe("2026-05-18");
  });
});
