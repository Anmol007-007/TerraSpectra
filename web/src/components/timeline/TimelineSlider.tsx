import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useTimeline } from "../../hooks/useTimeline";
import { useUiStore } from "../../store/uiStore";
import type { PlaybackSpeed, TimelinePoint } from "../../types/timeline";
import { TimelineSkeleton } from "./TimelineSkeleton";

const SPEED_OPTIONS: PlaybackSpeed[] = [0.5, 1, 2, 4];

export interface TimelineSliderProps {
  pointsOverride?: TimelinePoint[];
  isLoadingOverride?: boolean;
}

export const TimelineSlider: React.FC<TimelineSliderProps> = ({
  pointsOverride,
  isLoadingOverride,
}) => {
  const { selectedSceneId, selectedDate, setSelectedDate } = useUiStore();
  const { data, isLoading } = useTimeline(selectedSceneId, selectedDate);

  const points = useMemo(
    () => pointsOverride ?? data?.points ?? [],
    [pointsOverride, data]
  );
  const loading = isLoadingOverride ?? (isLoading && !pointsOverride);

  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<PlaybackSpeed>(1);

  const activeIndex = useMemo(() => {
    if (points.length === 0) return 0;
    if (!selectedDate) return points.length - 1;
    const found = points.findIndex((p) => p.date === selectedDate);
    return found >= 0 ? found : points.length - 1;
  }, [points, selectedDate]);

  const activePoint = points[activeIndex] ?? null;

  // Initialize selectedDate when timeline loads
  useEffect(() => {
    if (points.length > 0 && !selectedDate) {
      setSelectedDate(points[points.length - 1].date);
    }
  }, [points, selectedDate, setSelectedDate]);

  // Playback timer
  useEffect(() => {
    if (!isPlaying || points.length <= 1) return;
    const intervalMs = Math.round(1400 / speed);
    const timer = window.setInterval(() => {
      const nextIdx = (activeIndex + 1) % points.length;
      setSelectedDate(points[nextIdx].date);
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [isPlaying, speed, activeIndex, points, setSelectedDate]);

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

  const cycleSpeed = useCallback(() => {
    setSpeed((prev) => {
      const nextIdx = (SPEED_OPTIONS.indexOf(prev) + 1) % SPEED_OPTIONS.length;
      return SPEED_OPTIONS[nextIdx];
    });
  }, []);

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
      className="h-full w-full px-4 flex items-center gap-4 select-none"
      data-testid="timeline-bar"
    >
      {/* Play / Pause Button */}
      <button
        type="button"
        onClick={togglePlay}
        aria-label={isPlaying ? "Pause timeline" : "Play timeline"}
        aria-pressed={isPlaying}
        data-testid="timeline-play-pause"
        className="h-9 w-9 shrink-0 rounded-full bg-[#1c2541] hover:bg-[#3a506b] border border-[#3a506b] flex items-center justify-center text-[#5bc0be] transition-colors focus:outline-none focus:ring-2 focus:ring-[#5bc0be]"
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

      {/* Playback Speed Control */}
      <button
        type="button"
        onClick={cycleSpeed}
        aria-label={`Playback speed ${speed}x`}
        data-testid="timeline-speed"
        className="h-7 px-2.5 shrink-0 rounded bg-[#1c2541] hover:bg-[#3a506b] border border-[#3a506b] text-xs font-mono text-slate-200 transition-colors focus:outline-none focus:ring-2 focus:ring-[#5bc0be]"
      >
        {speed}x
      </button>

      {/* Interactive Slider Track + Date Ticks */}
      <div className="flex-1 flex flex-col justify-center gap-1.5 min-w-0">
        <div
          role="slider"
          tabIndex={0}
          aria-label="Acquisition date slider"
          aria-valuemin={0}
          aria-valuemax={maxIdx}
          aria-valuenow={activeIndex}
          aria-valuetext={activePoint ? `${activePoint.date} (${Math.round(activePoint.mean_health * 100)}% health)` : ""}
          onKeyDown={handleKeyDown}
          data-testid="timeline-slider"
          className="relative h-4 flex items-center cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#5bc0be] rounded"
        >
          <div className="w-full h-1.5 rounded-full bg-[#1c2541] overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-[#5bc0be] to-[#f4a261] transition-all duration-150"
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
            className="pointer-events-none absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-3.5 h-3.5 rounded-full bg-[#5bc0be] border-2 border-[#0b132b] shadow"
            style={{ left: `${progressPct}%` }}
          />
        </div>

        {/* Date Ticks */}
        <div className="flex items-center justify-between gap-1" role="group" aria-label="Acquisition date ticks">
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
                aria-current={isActive ? "date" : undefined}
                data-testid={`timeline-tick-${pt.date}`}
                className={`text-[11px] font-mono px-1.5 py-0.5 rounded transition-colors ${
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

      {/* Selected Date Summary Readout */}
      {activePoint && (
        <div
          className="hidden sm:flex items-center gap-3 shrink-0 pl-3 border-l border-[#3a506b] text-xs"
          data-testid="timeline-readout"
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
