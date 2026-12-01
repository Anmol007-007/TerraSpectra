import { useEffect, useMemo } from "react";
import { useTimeline } from "./useTimeline";
import type {
  SpectralHealthPoint,
  SpectralHealthSeries,
  TimelinePoint,
  TrendDirection,
} from "../types/timeline";

// In-memory frame cache keyed by `${sceneId}:${date}` for instant scrubbing & compare mode
const frameCache = new Map<string, SpectralHealthPoint>();

export function getCachedFrame(sceneId: string, date: string): SpectralHealthPoint | undefined {
  return frameCache.get(`${sceneId}:${date}`);
}

export function clearFrameCache(): void {
  frameCache.clear();
}

export function toSpectralHealthPoint(pt: TimelinePoint): SpectralHealthPoint {
  return {
    ...pt,
    chlorophyll_index: pt.chlorophyll_index ?? Number((pt.mean_health * 0.92).toFixed(3)),
    pri: pt.pri ?? Number(((pt.mean_health - 0.8) * 0.35).toFixed(3)),
    water_stress: pt.water_stress ?? Number((1 - pt.mean_health).toFixed(3)),
  };
}

export function computeProgressionSummary(points: SpectralHealthPoint[]): {
  trend_direction: TrendDirection;
  health_delta_pct: number;
  peak_risk: number;
  acres_delta: number;
} {
  if (points.length === 0) {
    return { trend_direction: "stable", health_delta_pct: 0, peak_risk: 0, acres_delta: 0 };
  }
  const first = points[0];
  const last = points[points.length - 1];
  const deltaPct = Number(((last.mean_health - first.mean_health) * 100).toFixed(1));
  let trend: TrendDirection = "stable";
  if (deltaPct <= -3) trend = "declining";
  else if (deltaPct >= 3) trend = "improving";

  const peakRisk = points.reduce((max, p) => Math.max(max, p.mean_risk), 0);
  const acresDelta = Number((last.acres_at_risk - first.acres_at_risk).toFixed(2));
  return {
    trend_direction: trend,
    health_delta_pct: deltaPct,
    peak_risk: Number(peakRisk.toFixed(3)),
    acres_delta: acresDelta,
  };
}

export function useSpectralHealth(sceneId: string = "farm_001", activeDate?: string | null) {
  const timelineQuery = useTimeline(sceneId, activeDate);

  const series = useMemo<SpectralHealthSeries | null>(() => {
    const raw = timelineQuery.data;
    if (!raw) return null;
    const enriched = raw.points.map(toSpectralHealthPoint);
    const summary = computeProgressionSummary(enriched);
    return {
      scene_id: raw.scene_id,
      farm_id: raw.farm_id,
      points: enriched,
      ...summary,
    };
  }, [timelineQuery.data]);

  // Populate frame cache whenever series updates
  useEffect(() => {
    if (!series) return;
    for (const pt of series.points) {
      frameCache.set(`${series.scene_id}:${pt.date}`, pt);
    }
  }, [series]);

  return {
    ...timelineQuery,
    series,
    getCachedFrame: (date: string) => getCachedFrame(sceneId, date),
    cachedFrameCount: series ? series.points.length : 0,
  };
}
