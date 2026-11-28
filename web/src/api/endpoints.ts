/**
 * Typed REST API endpoint functions matching docs/07_API_SPEC.md.
 * Mocks are opt-in via VITE_USE_MOCKS=true.
 */

import { z } from "zod";
import { apiClient } from "./client";
import { env } from "../utils/env";
import mockPredictionData from "./mocks/farm_001_result.json";
import mockAnalyticsData from "./mocks/analytics.json";
import mockZonesData from "./mocks/risk_zones.json";
import mockTimelineData from "./mocks/timeline.json";
import type { SceneTimeline } from "../types/timeline";

export const ModelInfoSchema = z.object({
  model_id: z.string(),
  arch: z.string(),
  version: z.string(),
  device: z.string(),
  loaded: z.boolean(),
  fp16: z.boolean(),
  input_shape: z.array(z.number()),
});

export type ModelInfo = z.infer<typeof ModelInfoSchema>;

export const SceneSummarySchema = z.object({
  scene_id: z.string(),
  farm_id: z.string(),
  acquired_date: z.string(),
  sensor: z.string(),
  bands: z.number(),
  rows: z.number(),
  cols: z.number(),
  gsd_m: z.number(),
  crs: z.string(),
  bounds: z.array(z.number()),
  total_acres: z.number(),
});

export type SceneSummary = z.infer<typeof SceneSummarySchema>;

export interface SceneListResponse {
  items: SceneSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface PredictRequestPayload {
  scene_id: string;
  model_id?: string;
  horizon_days?: number;
  tile_size?: number;
  overlap?: number;
  threshold?: number;
}

export interface PredictAcceptedResponse {
  job_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  scene_id: string;
  submitted_at: string;
}

export interface JobStatusResponse {
  job_id: string;
  scene_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  progress: number;
  created_at: string;
  completed_at: string | null;
  error: string | null;
}

export interface PredictResultResponse {
  scene_id: string;
  model_version: string;
  acquired: string;
  horizon_days: number;
  crs: string;
  gsd_m: number;
  origin: [number, number];
  cell_size_deg: [number, number];
  grid: {
    rows: number;
    cols: number;
    risk: number[][];
    severity: number[][];
    uncertainty: number[][];
    state: number[][];
  };
  zones: unknown;
  analytics: {
    total_acres: number;
    acres_at_risk: number;
    acres_by_state: { healthy: number; stressed: number; diseased: number };
    anomalies: Array<{
      id: string;
      label: string;
      wavelength_nm: number;
      delta: number;
      severity: string;
      affected_acres?: number;
    }>;
    hotspot_5acre_detected?: boolean;
    mean_uncertainty?: number;
    forecast_horizon_days?: number;
  };
}

export async function fetchModels(): Promise<ModelInfo[]> {
  if (env.useMocks) {
    return [
      {
        model_id: "hybrid_cnn_vit_v1",
        arch: "HybridCNNViT",
        version: "0.2.0",
        device: "cpu",
        loaded: true,
        fp16: false,
        input_shape: [1, 1, 32, 11, 11],
      },
      {
        model_id: "cnn3d_v1",
        arch: "CNN3DClassifier",
        version: "0.2.0",
        device: "cpu",
        loaded: true,
        fp16: false,
        input_shape: [1, 1, 32, 11, 11],
      },
    ];
  }
  const res = await apiClient<{ models: ModelInfo[] }>("/v1/models");
  return z.array(ModelInfoSchema).parse(res.models);
}

export async function fetchScenes(limit: number = 20, offset: number = 0): Promise<SceneListResponse> {
  if (env.useMocks) {
    return {
      items: [
        {
          scene_id: "farm_001",
          farm_id: "farm_001",
          acquired_date: "2026-06-01",
          sensor: "Hyperion-Synth",
          bands: 224,
          rows: 67,
          cols: 67,
          gsd_m: 30,
          crs: "EPSG:4326",
          bounds: [77.09, 28.61, 77.1105, 28.6285],
          total_acres: 998.31,
        },
      ],
      total: 1,
      limit,
      offset,
    };
  }
  return apiClient<SceneListResponse>(`/v1/scenes?limit=${limit}&offset=${offset}`);
}

export async function fetchScene(sceneId: string): Promise<SceneSummary> {
  if (env.useMocks) {
    const list = await fetchScenes();
    return list.items[0];
  }
  const res = await apiClient<SceneSummary>(`/v1/scenes/${sceneId}`);
  return SceneSummarySchema.parse(res);
}

export async function startPrediction(payload: PredictRequestPayload): Promise<PredictAcceptedResponse> {
  if (env.useMocks) {
    return {
      job_id: "job_mock_001",
      status: "queued",
      scene_id: payload.scene_id,
      submitted_at: new Date().toISOString(),
    };
  }
  return apiClient<PredictAcceptedResponse>("/v1/predict", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchJobStatus(jobId: string): Promise<JobStatusResponse> {
  if (env.useMocks) {
    return {
      job_id: jobId,
      scene_id: "farm_001",
      status: "succeeded",
      progress: 1.0,
      created_at: new Date().toISOString(),
      completed_at: new Date().toISOString(),
      error: null,
    };
  }
  return apiClient<JobStatusResponse>(`/v1/jobs/${jobId}`);
}

export async function fetchJobResult(jobId: string): Promise<PredictResultResponse> {
  if (env.useMocks) {
    return {
      scene_id: "farm_001",
      model_version: "0.2.0",
      acquired: "2026-06-01",
      horizon_days: 21,
      crs: "EPSG:4326",
      gsd_m: 30,
      origin: [77.09, 28.6285],
      cell_size_deg: [0.000285, 0.000285],
      grid: {
        rows: 67,
        cols: 67,
        risk: [[0.1]],
        severity: [[0.0]],
        uncertainty: [[0.05]],
        state: [[0]],
      },
      zones: mockZonesData,
      analytics: {
        total_acres: 1000,
        acres_at_risk: 4.67,
        acres_by_state: { healthy: 995.33, stressed: 4.67, diseased: 0 },
        anomalies: (mockAnalyticsData as { anomalies?: PredictResultResponse["analytics"]["anomalies"] }).anomalies ?? [],
      },
    };
  }
  return apiClient<PredictResultResponse>(`/v1/jobs/${jobId}/result`);
}

export async function fetchJobZones(jobId: string): Promise<unknown> {
  if (env.useMocks) {
    return mockZonesData;
  }
  return apiClient(`/v1/jobs/${jobId}/zones`);
}

export async function fetchSceneAnalytics(sceneId: string): Promise<unknown> {
  if (env.useMocks) {
    return mockAnalyticsData;
  }
  return apiClient(`/v1/scenes/${sceneId}/analytics`);
}

export const TimelinePointSchema = z.object({
  date: z.string(),
  scene_id: z.string(),
  mean_health: z.number(),
  mean_ndvi: z.number(),
  mean_risk: z.number(),
  acres_at_risk: z.number(),
  cloud_cover: z.number().default(0),
});

export const SceneTimelineSchema = z.object({
  scene_id: z.string(),
  farm_id: z.string(),
  points: z.array(TimelinePointSchema),
});

export async function fetchSceneTimeline(sceneId: string): Promise<SceneTimeline> {
  if (env.useMocks) {
    const parsed = SceneTimelineSchema.parse(mockTimelineData);
    return { ...parsed, scene_id: sceneId };
  }
  const res = await apiClient<SceneTimeline>(`/v1/scenes/${sceneId}/timeline`);
  return SceneTimelineSchema.parse(res);
}

export { mockPredictionData, mockTimelineData };
