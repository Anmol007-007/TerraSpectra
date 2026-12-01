import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  computeProgressionSummary,
  toSpectralHealthPoint,
  useSpectralHealth,
} from "../../hooks/useSpectralHealth";
import { useUiStore } from "../../store/uiStore";
import type { CompareMode, PlaybackSpeed, SpectralHealthSeries, TimelinePoint } from "../../types/timeline";
import { ProgressionStatsCard } from "./ProgressionStatsCard";
import { SpectralHealthChart } from "./SpectralHealthChart";
import { TimelineSkeleton } from "./TimelineSkeleton";

const SPEED_OPTIONS: PlaybackSpeed[] = [0.5, 1, 2, 4];
const COMPARE_MODES: CompareMode[] = ["off", "side-by-side", "swipe"];

export interface TimelineSliderProps {
  pointsOverride?: TimelinePoint[];
  isLoadingOverride?: boolean;
}

export const TimelineSlider: React.FC<TimelineSliderProps> = ({
  pointsOverride,
  isLoadingOverride,
}) => {
  const {
    selectedSceneId,
    selectedDate,
    setSelectedDate,
    compareMode,
    setCompareMode,
    compareDate,
    setCompareDate,
  } = useUiStore();
  const { data, series, isLoading } = useSpectralHealth(selectedSceneId, selectedDate);

  const points = useMemo(
    () => pointsOverride ?? data?.points ?? [],
    [pointsOverride, data]
  );
  const effectiveSeries = useMemo<SpectralHealthSeries | null>(() => {
    if (pointsOverride) {
      const enriched = pointsOverride.map(toSpectralHealthPoint);
      return {
        scene_id: selectedSceneId,
        farm_id: "farm_001",
        points: enriched,
        ...computeProgressionSummary(enriched),
      };
    }
    return series;
  }, [pointsOverride, series, selectedSceneId]);
  const loading = isLoadingOverride ?? (isLoading && !pointsOverride);

  const [isPlaying, setIsPlaying] = useState(false);
  const [loopPlayback, setLoopPlayback] = useState(true);
  const [speed, setSpeed] = useState<PlaybackSpeed>(1);
  const [showProgression, setShowProgression] = useState(false);

  const activeIndex = useMemo(() => {
    if (points.length === 0) return 0;
    if (!selectedDate) return points.length - 1;
    const found = points.findIndex((p) => p.date === selectedDate);
    return found >= 0 ? found : points.length - 1;
  }, [points, selectedDate]);

  const activePoint = points[activeIndex] ?? null;

  // Initialize selectedDate & baseline compareDate when timeline loads
  useEffect(() => {
    if (points.length > 0 && !selectedDate) {
      setSelectedDate(points[points.length - 1].date);
    }
    if (points.length > 0 && !compareDate) {
      setCompareDate(points[0].date);
    }
  }, [points, selectedDate, compareDate, setSelectedDate, setCompareDate]);

  // Playback timer with optional loop playback
  useEffect(() => {
    if (!isPlaying || points.length <= 1) return;
    const intervalMs = Math.round(1400 / speed);
    const timer = window.setInterval(() => {
      if (activeIndex + 1 >= points.length) {
        if (loopPlayback) {
          setSelectedDate(points[0].date);
        } else {
          setIsPlaying(false);
        }
      } else {
        setSelectedDate(points[activeIndex + 1].date);
      }
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [isPlaying, loopPlayback, speed, activeIndex, points, setSelectedDate]);

  const selectIndex = useCallback(
    (idx: number) => {
      if (points.length === 0) return;
      const clamped = Math.max(0, Math.min(points.length - 1, idx));
      setSelectedDate(points[clamped].date);
    },
    [points, setSelectedDate]
  );

  const togglePlay = useCallback(() => {
    setIsPlaying((prev) => !prev);
  }, []);

  const toggleLoop = useCallback(() => {
    setLoopPlayback((prev) => !prev);
  }, []);

  const cycleSpeed = useCallback(() => {
    setSpeed((prev) => {
      const nextIdx = (SPEED_OPTIONS.indexOf(prev) + 1) % SPEED_OPTIONS.length;
      return SPEED_OPTIONS[nextIdx];
    });
  }, []);

  const cycleCompareMode = useCallback(() => {
    const nextIdx = (COMPARE_MODES.indexOf(compareMode) + 1) % COMPARE_MODES.length;
    setCompareMode(COMPARE_MODES[nextIdx]);
  }, [compareMode, setCompareMode]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLDivElement>) => {
      if (points.length === 0) return;
      switch (e.key) {
        case "ArrowLeft":
        case "ArrowDown":
          e.preventDefault();
          setIsPlaying(false);
          selectIndex(activeIndex - 1);
          break;
        case "ArrowRight":
        case "ArrowUp":
          e.preventDefault();
          setIsPlaying(false);
          selectIndex(activeIndex + 1);
          break;
        case "Home":
          e.preventDefault();
          setIsPlaying(false);
          selectIndex(0);
          break;
        case "End":
          e.preventDefault();
          setIsPlaying(false);
          selectIndex(points.length - 1);
          break;
        case " ":
        case "Enter":
          e.preventDefault();
          togglePlay();
          break;
        default:
          break;
      }
    },
    [points.length, activeIndex, selectIndex, togglePlay]
  );

  if (loading) {
    return <TimelineSkeleton />;
  }

  if (points.length === 0) {
    return (
      <div
        className="h-full w-full px-4 flex items-center justify-center text-xs text-slate-400"
        data-testid="timeline-empty"
      >
        No historical acquisitions available for this scene.
      </div>
    );
  }

  const maxIdx = Math.max(0, points.length - 1);
  const progressPct = maxIdx > 0 ? (activeIndex / maxIdx) * 100 : 100;

  return (
    <section
      aria-label="Historical acquisition timeline"
      className="relative h-full w-full px-4 flex items-center gap-3 select-none"
      data-testid="timeline-bar"
    >
      {/* Expandable Spectral Health Chart & Progression Card */}
      {showProgression && effectiveSeries && (
        <div
          className="absolute bottom-full left-4 right-4 mb-2 z-30 rounded-xl bg-[#141d36]/95 backdrop-blur border border-[#3a506b] p-3 shadow-2xl grid grid-cols-1 md:grid-cols-3 gap-3 transition-all duration-300 ease-out"
          data-testid="progression-drawer"
          role="region"
          aria-label="Spectral health progression chart and statistics"
        >
          <div className="md:col-span-2">
            <SpectralHealthChart
              points={effectiveSeries.points}
              selectedDate={selectedDate}
              onSelectDate={(date) => {
                setIsPlaying(false);
                setSelectedDate(date);
              }}
            />
          </div>
          <ProgressionStatsCard series={effectiveSeries} />
        </div>
      )}

      {/* Playback Controls Group */}
      <div className="flex items-center gap-1.5 shrink-0" role="group" aria-label="Playback controls">
        <button
          type="button"
          onClick={togglePlay}
          aria-label={isPlaying ? "Pause timeline" : "Play timeline"}
          aria-pressed={isPlaying}
          data-testid="timeline-play-pause"
          className="h-9 w-9 shrink-0 rounded-full bg-[#1c2541] hover:bg-[#3a506b] border border-[#3a506b] flex items-center justify-center text-[#5bc0be] transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-[#5bc0be]"
        >
          {isPlaying ? (
            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <rect x="6" y="5" width="4" height="14" rx="1" />
              <rect x="14" y="5" width="4" height="14" rx="1" />
            </svg>
          ) : (
            <svg className="w-4 h-4 ml-0.5" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <polygon points="6,4 20,12 6,20" />
            </svg>
          )}
        </button>

        <button
          type="button"
          onClick={toggleLoop}
          aria-label={loopPlayback ? "Disable loop playback" : "Enable loop playback"}
          aria-pressed={loopPlayback}
          data-testid="timeline-loop-toggle"
          title={loopPlayback ? "Loop playback enabled" : "Loop playback disabled"}
          className={`h-7 px-2 rounded border text-[11px] font-medium transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-[#5bc0be] ${
            loopPlayback
              ? "bg-[#5bc0be]/20 border-[#5bc0be]/60 text-[#5bc0be]"
              : "bg-[#1c2541] border-[#3a506b] text-slate-400 hover:text-slate-200"
          }`}
        >
          Loop
        </button>

        <button
          type="button"
          onClick={cycleSpeed}
          aria-label={`Playback speed ${speed}x`}
          data-testid="timeline-speed"
          className="h-7 px-2.5 shrink-0 rounded bg-[#1c2541] hover:bg-[#3a506b] border border-[#3a506b] text-xs font-mono text-slate-200 transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-[#5bc0be]"
        >
          {speed}x
        </button>
      </div>

      {/* Interactive Slider Track + Date Ticks */}
      <div className="flex-1 flex flex-col justify-center gap-1.5 min-w-0">
        <div
          role="slider"
          tabIndex={0}
          aria-label="Acquisition date slider"
          aria-valuemin={0}
          aria-valuemax={maxIdx}
          aria-valuenow={activeIndex}
          aria-valuetext={
            activePoint
              ? `${activePoint.date} (${Math.round(activePoint.mean_health * 100)}% health)`
              : ""
          }
          onKeyDown={handleKeyDown}
          data-testid="timeline-slider"
          className="relative h-4 flex items-center cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#5bc0be] rounded"
        >
          <div className="w-full h-1.5 rounded-full bg-[#1c2541] overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-[#5bc0be] to-[#f4a261] transition-all duration-300 ease-out"
              style={{ width: `${progressPct}%` }}
            />
          </div>
          <input
            type="range"
            min={0}
            max={maxIdx}
            step={1}
            value={activeIndex}
            onChange={(e) => {
              setIsPlaying(false);
              selectIndex(Number(e.target.value));
            }}
            aria-label="Select acquisition date index"
            className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          />
          <div
            className="pointer-events-none absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-3.5 h-3.5 rounded-full bg-[#5bc0be] border-2 border-[#0b132b] shadow transition-all duration-300 ease-out"
            style={{ left: `${progressPct}%` }}
          />
        </div>

        {/* Date Ticks */}
        <div
          className="flex items-center justify-between gap-1"
          role="group"
          aria-label="Acquisition date ticks"
        >
          {points.map((pt, idx) => {
            const isActive = idx === activeIndex;
            return (
              <button
                key={pt.date}
                type="button"
                onClick={() => {
                  setIsPlaying(false);
                  selectIndex(idx);
                }}
                aria-label={`Select acquisition ${pt.date}`}
                aria-current={isActive ? "date" : undefined}
                data-testid={`timeline-tick-${pt.date}`}
                className={`text-[11px] font-mono px-1.5 py-0.5 rounded transition-colors duration-200 ${
                  isActive
                    ? "bg-[#5bc0be]/20 text-[#5bc0be] font-semibold"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {pt.date}
              </button>
            );
          })}
        </div>
      </div>

      {/* Compare Mode & Progression Chart Toggles */}
      <div className="flex items-center gap-1.5 shrink-0" role="group" aria-label="Timeline analysis tools">
        <button
          type="button"
          onClick={cycleCompareMode}
          aria-label={`Compare mode: ${compareMode}`}
          aria-pressed={compareMode !== "off"}
          data-testid="timeline-compare-toggle"
          className={`h-7 px-2.5 rounded border text-[11px] font-medium transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-[#5bc0be] ${
            compareMode !== "off"
              ? "bg-[#5bc0be]/20 border-[#5bc0be]/60 text-[#5bc0be]"
              : "bg-[#1c2541] border-[#3a506b] text-slate-300 hover:bg-[#3a506b]"
          }`}
        >
          {compareMode === "off"
            ? "Compare"
            : compareMode === "side-by-side"
              ? "Split"
              : "Swipe"}
        </button>

        <button
          type="button"
          onClick={() => setShowProgression((p) => !p)}
          aria-label="Toggle spectral health progression chart"
          aria-expanded={showProgression}
          data-testid="timeline-chart-toggle"
          className={`h-7 px-2.5 rounded border text-[11px] font-medium transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-[#5bc0be] ${
            showProgression
              ? "bg-[#5bc0be]/20 border-[#5bc0be]/60 text-[#5bc0be]"
              : "bg-[#1c2541] border-[#3a506b] text-slate-300 hover:bg-[#3a506b]"
          }`}
        >
          Trend
        </button>
      </div>

      {/* Selected Date Summary Readout */}
      {activePoint && (
        <div
          className="hidden sm:flex items-center gap-3 shrink-0 pl-3 border-l border-[#3a506b] text-xs"
          data-testid="timeline-readout"
          aria-live="polite"
        >
          <div>
            <div className="text-[10px] uppercase tracking-wider text-slate-400">Selected</div>
            <div className="font-mono font-semibold text-slate-100">{activePoint.date}</div>
          </div>
          <div>
            <div className="text-[10px] uppercase tracking-wider text-slate-400">Health</div>
            <div className="font-mono text-[#5bc0be]">
              {Math.round(activePoint.mean_health * 100)}%
            </div>
          </div>
          <div>
            <div className="text-[10px] uppercase tracking-wider text-slate-400">At Risk</div>
            <div className="font-mono text-[#f4a261]">{activePoint.acres_at_risk.toFixed(1)} ac</div>
          </div>
        </div>
      )}
    </section>
  );
};
