export type PlaybackSpeed = 0.5 | 1 | 2 | 4;

export type CompareMode = "off" | "side-by-side" | "swipe";

export type TrendDirection = "improving" | "stable" | "declining";

export interface TimelinePoint {
  date: string;
  scene_id: string;
  mean_health: number;
  mean_ndvi: number;
  mean_risk: number;
  acres_at_risk: number;
  cloud_cover: number;
  chlorophyll_index?: number;
  pri?: number;
  water_stress?: number;
}

export interface SceneTimeline {
  scene_id: string;
  farm_id: string;
  points: TimelinePoint[];
}

export interface SpectralHealthPoint extends TimelinePoint {
  chlorophyll_index: number;
  pri: number;
  water_stress: number;
}

export interface SpectralHealthSeries {
  scene_id: string;
  farm_id: string;
  points: SpectralHealthPoint[];
  trend_direction: TrendDirection;
  health_delta_pct: number;
  peak_risk: number;
  acres_delta: number;
}
