export type PlaybackSpeed = 0.5 | 1 | 2 | 4;

export interface TimelinePoint {
  date: string;
  scene_id: string;
  mean_health: number;
  mean_ndvi: number;
  mean_risk: number;
  acres_at_risk: number;
  cloud_cover: number;
}

export interface SceneTimeline {
  scene_id: string;
  farm_id: string;
  points: TimelinePoint[];
}
